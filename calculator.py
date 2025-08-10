from dataclasses import dataclass
from typing import Optional, Self
import yaml
from dixi_getter import dixi_get_processed
from termcolor import colored, cprint
import math

import argparse

args = argparse.ArgumentParser()
args.add_argument("--datafile", default="real_data/data.yml")
args.add_argument("plan")
args.add_argument(
    "--print_products", action="store_true", help="Prints product usage for every meal"
)
args.add_argument(
    "--absolute",
    action="store_true",
    help="Prints absolute values of calories-proteins-fats-carbos instead of relative to norm",
)
args.add_argument(
    "--print_sum", action="store_true", help="Prints summary mass and cost"
)
args.add_argument(
    "--disable_comments",
    action="store_true",
    help="Removes comments and day names in plan",
)
args.add_argument(
    "--disable_food_value",
    action="store_true",
    help="Doesn't display consumption for each meal",
)
args.add_argument(
    "--yaml", action="store_true", help="Prints all used products in yml format"
)

args = args.parse_args()
# constants

with open(args.datafile, encoding="utf-8") as f:
    data = yaml.safe_load(f)

with open("constants.yml", encoding="utf-8") as f:
    constants = yaml.safe_load(f)


with open(args.plan, encoding="utf-8") as f:
    plan = yaml.safe_load(f)


def split_strip(st, spl=","):
    return [s.strip() for s in st.split(spl)]


@dataclass(frozen=True)
class FoodValue:
    calories: float
    protein: float
    fat: float
    carbos: float

    def __add__(self, other: Self):
        return FoodValue(
            calories=self.calories + other.calories,
            protein=self.protein + other.protein,
            fat=self.fat + other.fat,
            carbos=self.carbos + other.carbos,
        )

    def __mul__(self, other: float):
        return FoodValue(
            calories=self.calories * other,
            protein=self.protein * other,
            fat=self.fat * other,
            carbos=self.carbos * other,
        )

    def __str__(self) -> str:
        return f"{self.calories:.3f} kcal, {self.protein:.3f} prot, {self.fat:.3f} fat, {self.carbos:.3f} cb"

    @staticmethod
    def from_list(data: list[float]):
        return FoodValue(calories=data[0], protein=data[1], fat=data[2], carbos=data[3])

    @staticmethod
    def new():
        return FoodValue(0, 0, 0, 0)


needed_const: FoodValue = FoodValue.from_list(
    [
        constants["Потребность"]["ккал"],
        constants["Потребность"]["белки"],
        constants["Потребность"]["жиры"],
        constants["Потребность"]["углеводы"],
    ]
)


@dataclass(frozen=True)
class ProductInfo:
    name: str
    cost: float
    weight: float
    food_value: FoodValue
    place: str
    servings: Optional[int]
    unpacked: bool
    volume: float = 1

    def __hash__(self) -> int:
        return hash(
            (
                self.name,
                self.cost,
                self.weight,
                self.food_value,
                self.place,
                self.servings,
                self.volume,
            )
        )

    def is_fitted(self) -> bool:
        return self.servings is None

    def get_portion_size(self) -> Optional[float]:
        "Should be used only if is_fitted is true"
        if self.servings is not None:
            return self.weight / self.servings


def expand_product(name, product) -> ProductInfo:
    if "dixi" in product:
        url = product["dixi"]
        food = dixi_get_processed(url)
        return ProductInfo(
            name=name,
            cost=food.cost,
            weight=food.weight,
            food_value=FoodValue.from_list(food.food_value),
            place="dixi: " + url,
            volume=product.get("volume", 1),
            unpacked=product.get("servings", 0) is None,
            servings=product.get("servings", None),
        )
    return ProductInfo(
        name=name,
        cost=product["cost"],
        weight=product["weight"],
        food_value=FoodValue.from_list(list(map(float, product["value"].split("-")))),
        place=product["place"] if "place" in product else "?",
        volume=product.get("volume", 1),
        unpacked=product.get("servings", 0) is None,
        servings=product.get("servings", None),
    )


needed_const: FoodValue = FoodValue.from_list(
    [
        constants["Потребность"]["ккал"],
        constants["Потребность"]["белки"],
        constants["Потребность"]["жиры"],
        constants["Потребность"]["углеводы"],
    ]
)

products: dict[str, ProductInfo] = {}
for item in data:
    p = expand_product(item, data[item])
    products[p.name] = p

n_people = 0


def set_people(n: int):
    global n_people
    n_people = n


def comment(s: str):
    if not args.disable_comments and not args.yaml:
        cprint(s, "light_grey")


usage: dict[str, float] = {}


def print_usage():
    comment("\nUsage")

    sum_cost = 0
    mass_sum = 0
    big_mass = 0
    for p_name, amount in usage.items():
        p = products[p_name]
        cost = amount / p.weight * p.cost
        if not args.yaml:
            percent = (
                colored(f"{amount / p.weight * 100:.1f}% — {amount:>.0f} г", "green")
                if not p.unpacked
                else colored(f"{amount} г", "red")
            )
            mass_sum += amount
            big_mass += (
                math.ceil(amount / p.weight) * p.weight if not p.unpacked else amount
            )
            sum_cost += cost
            print(f"{p_name:<30}", f"{percent:<10}", f"\t{cost:>4.0f}₽")
        else:
            print(p_name + ":")
            # if p.unpacked:
            print(f"  mass: {amount / 1e3:.2f}")
            # else:
            #    print(f"  mass: {amount / p.weight}")
            print(f"  size: {amount * p.volume / 1e3:.2f}")
            packs = "" if p.unpacked else f"packs: {amount / p.weight:.1f}"
            print(f'  comment: "cost: {cost:.0f}₽, {packs}, {p.place}"')

    if args.print_sum:
        print(f"{"":<40}= {sum_cost:>4.0f}₽")
        print(f"Масса: {mass_sum/1e3:.2f} кг ({big_mass/1e3:.2f} без отсыпки)")


def use_product(product: ProductInfo, mass: float):
    global usage
    if args.print_products:
        if product.servings is None:
            print(f"\t\t {product.name:<20} \t {mass * n_people:.0f} г")
        else:
            print(
                f"\t\t {product.name:<20} \t ×{mass * n_people / (product.weight / product.servings):.0f} servings ({mass * n_people:.0f} г)"
            )
    usage[product.name] = usage.get(product.name, 0.0) + mass * n_people


def get_serving(product: ProductInfo):
    if product.servings != None:
        return product.weight / product.servings
    if product.name in rations:
        return rations[product.name]
    raise ValueError(f"Unknown serving value: {product.name}")


rations = plan["rations"]
timetable = plan["timetable"]
recipes = plan["recipes"]

if len(err := set(products.keys()) & set(recipes.keys())) != 0:
    raise ValueError(f"Both in recipes and products: {err}")


def use_recipe(recipe_name: str) -> FoodValue:
    value = FoodValue.new()
    for component in recipes[recipe_name]:
        if len(comps := component.split()) == 2:
            p = products[comps[1]]
            amount = float(comps[0])
        else:
            if component in recipes:
                value += use_recipe(component)
                continue
            else:
                p = products[component]
                amount = get_serving(p)
        use_product(p, amount)
        value += p.food_value * (amount / 100)
    return value


def percent_string(fv: FoodValue):
    if not args.absolute:
        return (
            colored(
                f"{fv.calories / needed_const.calories * 100:.1f}% ",
                "yellow",
            )
            + colored(
                f"{fv.protein / needed_const.protein * 100:.1f}% ",
                "green",
            )
            + colored(f"{fv.fat / needed_const.fat * 100:.1f}% ", "red")
            + colored(
                f"{fv.carbos / needed_const.carbos * 100:.1f}%",
                "blue",
            )
        )
    else:
        return (
            colored(
                f"{fv.calories:.1f} kkcal ",
                "yellow",
            )
            + colored(
                f"protein: {fv.protein:.1f} g ",
                "green",
            )
            + colored(f"fat: {fv.fat:.1f} g ", "red")
            + colored(
                f"carbos: {fv.carbos:.1f} g ",
                "blue",
            )
        )


for day in timetable:
    comment(day)
    day_value = FoodValue.new()
    for meal in timetable[day]:
        if type(meal) == str:
            assert meal[0] == "="
            eval(meal[1:])
            continue

        for submeal in meal:
            food_types = split_strip(meal[submeal])
            submeal_food_value = FoodValue.new()

            for food in food_types:
                if food in products:
                    p = products[food]
                    per_pers_amount = get_serving(p)
                    submeal_food_value += p.food_value * (per_pers_amount / 100)
                    use_product(p, per_pers_amount)
                else:
                    submeal_food_value += use_recipe(food)

            if not args.yaml:
                if not args.disable_food_value:
                    print("\t", submeal, percent_string(submeal_food_value))
                if args.print_products:
                    print(" " * 20 + "–" * 30)
            day_value += submeal_food_value
    if not args.disable_food_value and not args.yaml:
        print("Summary:", percent_string(day_value))

print_usage()
