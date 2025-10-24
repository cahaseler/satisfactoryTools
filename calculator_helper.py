"""
Helper module for Claude to quickly answer Satisfactory production questions.

This module loads the calculator once and provides simple functions for
answering common questions about production optimization.
"""

from satisfactory_calculator import (
    RecipeDatabase, ProductionCalculator, ConstraintOptimizer,
    format_production_chain, format_optimization_result
)

# Initialize once
db = RecipeDatabase()
calc = ProductionCalculator(db)
optimizer = ConstraintOptimizer(db)


def find_recipes_for(item: str, show_alternates: bool = True):
    """Find all recipes that produce an item"""
    recipes = db.get_recipes_producing(item, include_alternates=show_alternates)

    if not recipes:
        return f"No recipes found for {item}"

    lines = [f"Recipes producing {item}:"]
    for recipe in recipes:
        alt = " (ALTERNATE)" if recipe.is_alternate else ""
        lines.append(f"\n  • {recipe.name}{alt}")
        lines.append(f"    Machine: {recipe.machine}")
        lines.append(f"    Time: {recipe.time}s")
        lines.append(f"    Power: {recipe.power_consumption} MW")
        lines.append(f"    Inputs: {recipe.inputs}")
        lines.append(f"    Output rate: {recipe.items_per_minute(item):.2f}/min per machine")

    return '\n'.join(lines)


def calculate_production(item: str, target_rate: float, recipe_name: str = None):
    """Calculate machines needed for a target production rate"""
    try:
        result = calc.calculate_simple_production(item, target_rate, recipe_name)

        lines = [
            f"To produce {target_rate:.2f} {item}/min:",
            f"  Recipe: {result['recipe']}",
            f"  Machines: {result['machines_needed']:.2f} {result['machine']}",
            f"  Power: {result['power_consumption']:.2f} MW",
            "",
            "Input requirements:"
        ]

        for input_item, rate in result['input_requirements'].items():
            lines.append(f"  • {input_item}: {rate:.2f}/min")

        return '\n'.join(lines)
    except Exception as e:
        return f"Error: {e}"


def optimize_with_resources(item: str, available_resources: dict,
                           specific_recipes: list = None):
    """
    Optimize production given resource constraints.

    Example:
        optimize_with_resources("Iron Ingot",
                              {"Iron Ore": 600, "Limestone": 400},
                              ["Iron Ingot", "Basic Iron Ingot"])
    """
    try:
        result = optimizer.optimize_production(
            item,
            available_resources,
            recipes_to_consider=specific_recipes
        )
        return format_optimization_result(result)
    except Exception as e:
        return f"Error: {e}"


def expand_chain(item: str, target_rate: float, available_resources: dict = None,
                preferred_recipes: dict = None):
    """
    Expand a full production chain to show all intermediate steps.

    Args:
        item: Target item to produce
        target_rate: Target production rate (per minute)
        available_resources: Dict of resource -> available rate (items you have)
        preferred_recipes: Dict of item -> recipe name (to specify alternates)
    """
    try:
        chain = calc.expand_production_chain(
            item, target_rate,
            available_resources=available_resources,
            preferred_recipes=preferred_recipes
        )
        return format_production_chain(chain)
    except Exception as e:
        return f"Error: {e}"


def search_recipes(search_term: str):
    """Search for recipes by name"""
    recipes = db.find_recipes(search_term)

    if not recipes:
        return f"No recipes found matching '{search_term}'"

    lines = [f"Recipes matching '{search_term}':"]
    for recipe in recipes[:10]:  # Limit to 10 results
        alt = " (ALT)" if recipe.is_alternate else ""
        lines.append(f"  • {recipe.name}{alt}")

    if len(recipes) > 10:
        lines.append(f"  ... and {len(recipes) - 10} more")

    return '\n'.join(lines)


# Quick reference
def help():
    """Show available helper functions"""
    return """
Available helper functions:

1. find_recipes_for(item, show_alternates=True)
   - Find all recipes that produce an item
   - Example: find_recipes_for("Iron Ingot")

2. calculate_production(item, target_rate, recipe_name=None)
   - Calculate machines needed for target production
   - Example: calculate_production("Heavy Modular Frame", 10)

3. optimize_with_resources(item, available_resources, specific_recipes=None)
   - Optimize production given resource constraints
   - Example: optimize_with_resources("Iron Ingot",
                                     {"Iron Ore": 600, "Limestone": 400},
                                     ["Iron Ingot", "Basic Iron Ingot"])

4. expand_chain(item, target_rate, available_resources=None, preferred_recipes=None)
   - Expand full production chain to raw resources
   - Example: expand_chain("Modular Frame", 20,
                          available_resources={"Iron Ore": 500})

5. search_recipes(search_term)
   - Search for recipes by name
   - Example: search_recipes("iron")

Access the raw objects:
- db: RecipeDatabase
- calc: ProductionCalculator
- optimizer: ConstraintOptimizer
"""


if __name__ == "__main__":
    print(help())
