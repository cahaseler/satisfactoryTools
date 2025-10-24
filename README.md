# Satisfactory Production Calculator

A Python toolkit for optimizing production chains in Satisfactory, with support for complex constraints like limited resources and alternate recipes.

## Features

- **Recipe Database**: Query all Satisfactory recipes including alternates
- **Production Calculator**: Calculate machines/resources needed for target output
- **Constraint Optimizer**: Optimize production given resource limits (uses linear programming)
- **Production Chain Expansion**: Recursively expand recipes to raw resources
- **Claude Integration**: Natural language interface for production questions

## Installation

```bash
pip install scipy  # Required for optimization
```

## Usage

### As a Library

```python
from calculator_helper import *

# Find recipes for an item
print(find_recipes_for("Iron Ingot"))

# Calculate production requirements
print(calculate_production("Heavy Modular Frame", 10))

# Optimize with resource constraints
print(optimize_with_resources(
    "Iron Ingot",
    {"Iron Ore": 600, "Limestone": 400},
    ["Iron Ingot", "Basic Iron Ingot"]
))

# Expand full production chain
print(expand_chain("Modular Frame", 20))
```

### With Claude

Just ask questions naturally! Claude has access to these tools and can:
- Answer "What recipes produce X?"
- Calculate "How many machines do I need for X per minute?"
- Optimize "I have X iron and Y limestone, what's the best way to make ingots?"
- Plan "Show me the full production chain for X"

## Example Questions

- "I have 600 iron ore/min and 400 limestone/min. What's the optimal mix of basic and alternate iron ingot recipes?"
- "How many manufacturers do I need for 10 heavy modular frames per minute?"
- "What are all the alternate recipes for iron ingots?"
- "Show me the full production chain for modular frames, assuming I have iron ore and limestone available"

## Files

- `recipes.json` - Complete Satisfactory recipe database
- `satisfactory_calculator.py` - Core calculator classes
- `calculator_helper.py` - Convenient helper functions for quick queries

## How It Works

The optimizer uses linear programming (scipy) to find the optimal mix of recipes given your constraints. For example, with limited limestone, it can determine the best balance between basic iron smelting (1 ore → 1 ingot) and the alternate foundry recipe (5 ore + 8 limestone → 10 ingots).
