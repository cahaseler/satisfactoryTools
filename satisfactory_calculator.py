"""
Satisfactory Production Calculator

A toolkit for calculating optimal production chains in Satisfactory,
handling complex constraints like mixed recipes and resource limits.
"""

import json
from typing import Dict, List, Optional, Tuple, Set
from dataclasses import dataclass
from fractions import Fraction


@dataclass
class Recipe:
    """Represents a single recipe in Satisfactory"""
    name: str
    inputs: Dict[str, float]
    outputs: Dict[str, float]
    time: float  # seconds per craft
    machine: str
    power_consumption: float
    tags: List[str]

    @property
    def is_alternate(self) -> bool:
        return "alternate" in self.tags

    @property
    def is_extraction(self) -> bool:
        return "extraction" in self.tags

    def items_per_minute(self, item: str, is_input: bool = False) -> float:
        """Calculate items per minute for a given input or output"""
        items_dict = self.inputs if is_input else self.outputs
        if item not in items_dict:
            return 0.0
        return (items_dict[item] / self.time) * 60


class RecipeDatabase:
    """Loads and provides access to Satisfactory recipe data"""

    def __init__(self, json_path: str = "recipes.json"):
        with open(json_path, 'r') as f:
            data = json.load(f)

        self.recipes: Dict[str, Recipe] = {}
        for name, recipe_data in data.items():
            # Skip recipes without outputs (power generation, etc.)
            if 'outputs' not in recipe_data:
                continue

            # Handle fractional time strings like "1/2"
            time = recipe_data['time']
            if isinstance(time, str):
                time = float(Fraction(time))

            self.recipes[name] = Recipe(
                name=name,
                inputs=recipe_data.get('inputs', {}),
                outputs=recipe_data['outputs'],
                time=time,
                machine=recipe_data['machine'],
                power_consumption=recipe_data['power_consumption'],
                tags=recipe_data['tags']
            )

    def get_recipes_producing(self, item: str, include_alternates: bool = True) -> List[Recipe]:
        """Find all recipes that produce a given item"""
        results = []
        for recipe in self.recipes.values():
            if item in recipe.outputs:
                if include_alternates or not recipe.is_alternate:
                    results.append(recipe)
        return results

    def get_recipes_consuming(self, item: str, include_alternates: bool = True) -> List[Recipe]:
        """Find all recipes that consume a given item"""
        results = []
        for recipe in self.recipes.values():
            if item in recipe.inputs:
                if include_alternates or not recipe.is_alternate:
                    results.append(recipe)
        return results

    def get_recipe(self, name: str) -> Optional[Recipe]:
        """Get a specific recipe by name"""
        return self.recipes.get(name)

    def find_recipes(self, search_term: str, include_alternates: bool = True) -> List[Recipe]:
        """Search for recipes by name"""
        search_lower = search_term.lower()
        results = []
        for recipe in self.recipes.values():
            if search_lower in recipe.name.lower():
                if include_alternates or not recipe.is_alternate:
                    results.append(recipe)
        return results


class ProductionCalculator:
    """Calculate production chains and resource requirements"""

    def __init__(self, db: RecipeDatabase):
        self.db = db

    def calculate_simple_production(self, target_item: str, target_rate: float,
                                   recipe_name: Optional[str] = None) -> Dict:
        """
        Calculate machines needed for a target production rate.

        Args:
            target_item: Item to produce
            target_rate: Target production rate (items/min)
            recipe_name: Specific recipe to use (if None, uses first default recipe)

        Returns:
            Dict with machines needed, power consumption, and input requirements
        """
        if recipe_name:
            recipe = self.db.get_recipe(recipe_name)
        else:
            recipes = self.db.get_recipes_producing(target_item, include_alternates=False)
            if not recipes:
                # Try with alternates
                recipes = self.db.get_recipes_producing(target_item, include_alternates=True)
            if not recipes:
                raise ValueError(f"No recipe found for {target_item}")
            recipe = recipes[0]

        if not recipe:
            raise ValueError(f"Recipe not found: {recipe_name}")

        # Calculate items per minute for this recipe
        items_per_min = recipe.items_per_minute(target_item)

        # Calculate number of machines needed
        machines_needed = target_rate / items_per_min

        # Calculate input requirements
        input_rates = {}
        for input_item, input_amount in recipe.inputs.items():
            input_per_min = recipe.items_per_minute(input_item, is_input=True)
            input_rates[input_item] = input_per_min * machines_needed

        return {
            'recipe': recipe.name,
            'machine': recipe.machine,
            'machines_needed': machines_needed,
            'power_consumption': recipe.power_consumption * machines_needed,
            'actual_production_rate': items_per_min * machines_needed,
            'input_requirements': input_rates
        }

    def expand_production_chain(self, target_item: str, target_rate: float,
                               max_depth: int = 10,
                               available_resources: Optional[Dict[str, float]] = None,
                               preferred_recipes: Optional[Dict[str, str]] = None) -> Dict:
        """
        Recursively expand a production chain to raw resources.

        Args:
            target_item: Item to produce
            target_rate: Target production rate (items/min)
            max_depth: Maximum recursion depth
            available_resources: Resources available (items/min) - won't expand these
            preferred_recipes: Map of item -> preferred recipe name

        Returns:
            Nested dict showing full production chain
        """
        if available_resources is None:
            available_resources = {}
        if preferred_recipes is None:
            preferred_recipes = {}

        # Check if this is an available resource
        if target_item in available_resources:
            return {
                'item': target_item,
                'rate': target_rate,
                'type': 'resource',
                'sufficient': available_resources[target_item] >= target_rate,
                'available': available_resources[target_item]
            }

        # Get the recipe to use
        recipe_name = preferred_recipes.get(target_item)
        production = self.calculate_simple_production(target_item, target_rate, recipe_name)

        result = {
            'item': target_item,
            'rate': target_rate,
            'recipe': production['recipe'],
            'machine': production['machine'],
            'machines': production['machines_needed'],
            'power': production['power_consumption'],
            'inputs': {}
        }

        # Recursively expand inputs (if not at max depth)
        if max_depth > 0:
            for input_item, input_rate in production['input_requirements'].items():
                result['inputs'][input_item] = self.expand_production_chain(
                    input_item, input_rate, max_depth - 1,
                    available_resources, preferred_recipes
                )

        return result


class ConstraintOptimizer:
    """
    Optimize production using linear programming to handle complex constraints
    like "I have X iron and Y limestone, what's the best way to make iron ingots?"
    """

    def __init__(self, db: RecipeDatabase):
        self.db = db
        try:
            from scipy.optimize import linprog
            self.linprog = linprog
            self.has_scipy = True
        except ImportError:
            self.has_scipy = False
            print("Warning: scipy not installed. Advanced optimization unavailable.")

    def optimize_production(self, target_item: str,
                          available_resources: Dict[str, float],
                          recipes_to_consider: Optional[List[str]] = None,
                          maximize: bool = True) -> Dict:
        """
        Optimize production of an item given resource constraints.

        Args:
            target_item: Item to produce
            available_resources: Dict of resource -> available rate (per minute)
            recipes_to_consider: Specific recipes to consider (None = all recipes)
            maximize: If True, maximize output; if False, just find feasible solution

        Returns:
            Dict with optimal recipe usage, production rate, and resource consumption
        """
        if not self.has_scipy:
            raise RuntimeError("scipy required for optimization")

        # Get recipes that can produce the target item
        if recipes_to_consider:
            recipes = [self.db.get_recipe(name) for name in recipes_to_consider]
            recipes = [r for r in recipes if r and target_item in r.outputs]
        else:
            recipes = self.db.get_recipes_producing(target_item)

        if not recipes:
            raise ValueError(f"No recipes found for {target_item}")

        # Build linear programming problem
        # Variables: number of machines for each recipe
        n_recipes = len(recipes)

        # Objective: maximize/minimize total production
        # (negative for maximization since linprog minimizes)
        c = []
        for recipe in recipes:
            production_rate = recipe.items_per_minute(target_item)
            c.append(-production_rate if maximize else production_rate)

        # Constraints: resource availability
        # For each resource, sum(recipe_i_consumption_rate * machines_i) <= available
        A_ub = []  # inequality constraint matrix
        b_ub = []  # inequality constraint bounds

        # Collect all resources used by any recipe
        all_resources = set()
        for recipe in recipes:
            all_resources.update(recipe.inputs.keys())

        for resource in all_resources:
            if resource not in available_resources:
                continue

            constraint_row = []
            for recipe in recipes:
                consumption_rate = recipe.items_per_minute(resource, is_input=True)
                constraint_row.append(consumption_rate)

            A_ub.append(constraint_row)
            b_ub.append(available_resources[resource])

        # Bounds: non-negative machines
        bounds = [(0, None) for _ in range(n_recipes)]

        # Solve
        result = self.linprog(c, A_ub=A_ub, b_ub=b_ub, bounds=bounds, method='highs')

        if not result.success:
            return {
                'success': False,
                'message': result.message
            }

        # Parse results
        recipe_usage = {}
        total_production = 0
        total_power = 0
        resource_usage = {r: 0 for r in all_resources if r in available_resources}

        for i, machines in enumerate(result.x):
            if machines > 0.01:  # Ignore negligible usage
                recipe = recipes[i]
                production_rate = recipe.items_per_minute(target_item) * machines
                recipe_usage[recipe.name] = {
                    'machines': machines,
                    'production_rate': production_rate,
                    'power': recipe.power_consumption * machines
                }
                total_production += production_rate
                total_power += recipe.power_consumption * machines

                # Track resource usage
                for resource, amount in recipe.inputs.items():
                    if resource in resource_usage:
                        usage_rate = recipe.items_per_minute(resource, is_input=True) * machines
                        resource_usage[resource] += usage_rate

        return {
            'success': True,
            'target_item': target_item,
            'total_production_rate': total_production,
            'total_power': total_power,
            'recipe_usage': recipe_usage,
            'resource_usage': resource_usage,
            'resource_availability': available_resources
        }


def format_optimization_result(result: Dict) -> str:
    """Pretty print an optimization result"""
    if not result['success']:
        return f"Optimization failed: {result['message']}"

    lines = [
        f"=== Optimization Result for {result['target_item']} ===",
        f"Total production: {result['total_production_rate']:.2f}/min",
        f"Total power: {result['total_power']:.2f} MW",
        "",
        "Recipe usage:"
    ]

    for recipe_name, usage in result['recipe_usage'].items():
        lines.append(f"  • {recipe_name}")
        lines.append(f"    Machines: {usage['machines']:.2f}")
        lines.append(f"    Production: {usage['production_rate']:.2f}/min")
        lines.append(f"    Power: {usage['power']:.2f} MW")

    lines.append("")
    lines.append("Resource usage:")
    for resource, usage in result['resource_usage'].items():
        available = result['resource_availability'][resource]
        pct = (usage / available * 100) if available > 0 else 0
        lines.append(f"  • {resource}: {usage:.2f}/{available:.2f} ({pct:.1f}%)")

    return '\n'.join(lines)


def format_production_chain(chain: Dict, indent: int = 0) -> str:
    """Pretty print a production chain"""
    lines = []
    prefix = "  " * indent

    if chain.get('type') == 'resource':
        status = "✓" if chain['sufficient'] else "✗"
        lines.append(f"{prefix}{status} {chain['item']}: {chain['rate']:.2f}/min "
                    f"(available: {chain['available']:.2f}/min)")
    else:
        lines.append(f"{prefix}• {chain['item']}: {chain['rate']:.2f}/min")
        lines.append(f"{prefix}  Recipe: {chain['recipe']}")
        lines.append(f"{prefix}  Machines: {chain['machines']:.2f} {chain['machine']}")
        lines.append(f"{prefix}  Power: {chain['power']:.2f} MW")

        if chain.get('inputs'):
            lines.append(f"{prefix}  Inputs:")
            for input_item, input_chain in chain['inputs'].items():
                lines.extend(format_production_chain(input_chain, indent + 2).split('\n'))

    return '\n'.join(lines)


if __name__ == "__main__":
    # Example usage
    db = RecipeDatabase()
    calc = ProductionCalculator(db)

    # Simple calculation
    print("=== Simple Heavy Modular Frame Production ===")
    result = calc.calculate_simple_production("Heavy Modular Frame", 10)
    print(f"Recipe: {result['recipe']}")
    print(f"Machines needed: {result['machines_needed']:.2f}")
    print(f"Power: {result['power_consumption']:.2f} MW")
    print(f"\nInput requirements (per minute):")
    for item, rate in result['input_requirements'].items():
        print(f"  {item}: {rate:.2f}/min")

    # Demonstrate constraint optimization with iron/limestone
    print("\n\n=== Iron Ingot Optimization Example ===")
    print("Scenario: 600 Iron Ore/min available, 400 Limestone/min available")
    print("Question: What's the optimal mix of basic and alternate recipes?\n")

    # First, let's see what recipes are available
    iron_recipes = db.get_recipes_producing("Iron Ingot")
    print("Available Iron Ingot recipes:")
    for recipe in iron_recipes:
        print(f"  • {recipe.name}")
        print(f"    Inputs: {recipe.inputs}")
        print(f"    Output rate: {recipe.items_per_minute('Iron Ingot'):.2f}/min per machine")

    # Now optimize
    optimizer = ConstraintOptimizer(db)
    if optimizer.has_scipy:
        # First optimization: only basic recipes using iron ore and limestone
        print("\nOptimization 1: Using only 'Iron Ingot' and 'Basic Iron Ingot' recipes")
        opt_result = optimizer.optimize_production(
            target_item="Iron Ingot",
            available_resources={
                "Iron Ore": 600,
                "Limestone": 400
            },
            recipes_to_consider=["Iron Ingot", "Basic Iron Ingot"]
        )
        print(format_optimization_result(opt_result))

        # Show the math behind it
        print("\nExplanation:")
        print("  Basic Iron Ingot: 5 Iron Ore + 8 Limestone → 10 Ingots (in 12s)")
        print("  Regular Iron Ingot: 1 Iron Ore → 1 Ingot (in 2s)")
        print("  With 600 Iron and 400 Limestone:")
        print("    - Basic recipe can make at most 600/5 = 120 batches (needs 960 limestone)")
        print("    - OR 400/8 = 50 batches (needs 250 iron, produces 500 ingots)")
        print("    - Use 50 batches of Basic (250 iron, 400 limestone → 500 ingots)")
        print("    - Use remaining 350 iron with Regular (350 ingots)")
        print("    - Total: 850 ingots/min")
    else:
        print("\nInstall scipy to run optimization: pip install scipy")
