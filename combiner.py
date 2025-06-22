from dataclasses import dataclass
from typing import Iterator, Optional, Self
import yaml
from dixi_getter import dixi_get_processed
from random import choice
from autograd import grad
import autograd.numpy as np
from termcolor import colored, cprint


# constants

with open("data.yml", encoding="utf-8") as f:
    data = yaml.safe_load(f)

with open("constants.yml", encoding="utf-8") as f:
    constants = yaml.safe_load(f)


with open("timetable.yml", encoding="utf-8") as f:
    timetable = yaml.safe_load(f)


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
    types: list[str]
    servings: Optional[int]
    volume: float = 1
    taste: float = 0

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
                self.taste,
            )
        )

    def is_fitted(self) -> bool:
        return self.servings is None

    def get_portion_size(self) -> Optional[float]:
        "Should be used only if is_fitted is true"
        if self.servings is not None:
            return self.weight / self.servings


def expand_product(name, product) -> Iterator[ProductInfo]:
    if "dixi" in product:
        if type(product["dixi"]) == str:
            product["dixi"] = [product["dixi"]]
        for url in product["dixi"]:
            food = dixi_get_processed(url)
            yield ProductInfo(
                name=name,
                cost=food.cost,
                weight=food.weight,
                food_value=FoodValue.from_list(food.food_value),
                place="dixi",
                volume=product.get("volume", 1),
                taste=product.get("taste", 0),
                servings=product.get("servings", None),
                types=split_strip(product["type"]),
            )
        return
    yield ProductInfo(
        name=name,
        cost=product["cost"],
        weight=product["weight"],
        food_value=FoodValue.from_list(list(map(float, product["value"].split("-")))),
        place=product["place"],
        volume=product.get("volume", 1),
        taste=product.get("taste", 0),
        servings=product.get("servings", None),
        types=split_strip(product["type"]),
    )


@dataclass(frozen=True)
class Meal:
    day: str
    people: int
    calories_ratio: float
    food_types: list[str]

    def needed_calories(self):
        return self.people * self.calories_ratio * needed_const.calories


@dataclass
class SelectedMeal:
    meal: Meal
    selected_products: list[ProductInfo]
    fitted_products: list[int]

    # selected amounts are grams
    def food_value(self, selected_amounts: list[float]):
        fv = FoodValue(0, 0, 0, 0)
        param_index = 0
        for i, p in enumerate(self.selected_products):
            if i in self.fitted_products:
                fv += p.food_value * (selected_amounts[param_index] / 100)
                param_index += 1
            else:
                size = p.get_portion_size()
                assert size is not None
                size *= self.meal.people
                fv += p.food_value * (size / 100)
        return fv

    # def calorie_badness(self, selected_amounts: list[float]) -> float:
    #    return (self.meal.needed_calories() - self.food_value(selected_amounts).calories) ** 2

    @staticmethod
    def select_random(meal: Meal) -> Self:  # type: ignore
        chosen_products: list[ProductInfo] = [
            choice(get_product_by_type(ft)) for ft in meal.food_types
        ]
        fitted_products = [i for i, p in enumerate(chosen_products) if p.is_fitted()]
        return SelectedMeal(
            meal=meal,
            selected_products=chosen_products,
            fitted_products=fitted_products,
        )

    def len(self) -> int:
        return len(self.fitted_products)

    def add_product_usage(
        self, selected_amounts: list[float], counter: dict[ProductInfo, float]
    ):
        param_index = 0
        for i, product in enumerate(self.selected_products):
            if i in self.fitted_products:
                counter[product] = counter.get(product, 0.0) + selected_amounts[param_index]  # type: ignore
                param_index += 1
            else:
                size = product.get_portion_size()
                assert size is not None
                size *= self.meal.people
                counter[product] = counter.get(product, 0.0) + size


@dataclass(frozen=True)
class Day:
    name: str
    meals: list[Meal]


@dataclass(frozen=True)
class SelectedDay:
    day: Day
    selected_meals: list[SelectedMeal]

    @staticmethod
    def select_random(day: Day) -> Self:  # type: ignore
        return SelectedDay(
            day=day,
            selected_meals=[SelectedMeal.select_random(meal) for meal in day.meals],
        )

    def calculate_food_value(self, food_amounts: list[float]):
        fv = FoodValue(0, 0, 0, 0)

        curr_amount_index = 0
        for meal in self.selected_meals:
            next_amount_index = curr_amount_index + meal.len()
            fv += meal.food_value(food_amounts[curr_amount_index:next_amount_index])
            curr_amount_index = next_amount_index

        return fv

    def calculate_deficiency(self, food_amounts: list[float]):
        fv = FoodValue(0, 0, 0, 0)
        df = 0.0

        curr_amount_index = 0
        for meal in self.selected_meals:
            next_amount_index = curr_amount_index + meal.len()
            meal_fv = meal.food_value(food_amounts[curr_amount_index:next_amount_index])
            fv += meal_fv
            df += (meal.meal.needed_calories() - meal_fv.calories) ** 2
            curr_amount_index = next_amount_index

        needed_fv = self.needed_food_value()

        df += (
            (needed_fv.calories - fv.calories) ** 2
            / 10.0
            * (3.0 if needed_fv.calories > fv.calories else 1.0)
        )
        df += (needed_fv.protein - fv.protein) ** 2
        df += (needed_fv.fat - fv.fat) ** 2 * (0.5 if needed_fv.fat > fv.fat else 6.0)
        df += (needed_fv.carbos - fv.carbos) ** 2
        return df

    def needed_food_value(self):
        ratio = 0

        for meal in self.selected_meals:
            ratio += meal.meal.calories_ratio
        people = min(meal.meal.people for meal in self.selected_meals)
        return needed_const * ratio * people

    def variable_len(self):
        return sum(meal.len() for meal in self.selected_meals)

    def add_product_usage(
        self, var_amounts: list[float], counter: dict[ProductInfo, float]
    ):
        curr_amount_index = 0
        for meal in self.selected_meals:
            next_amount_index = curr_amount_index + meal.len()
            meal.add_product_usage(
                var_amounts[curr_amount_index:next_amount_index], counter
            )
            curr_amount_index = next_amount_index


@dataclass(frozen=True)
class Timetable:
    days: list[Day]


@dataclass(frozen=True)
class FilledTimetable:
    selected_days: list[SelectedDay]

    @staticmethod
    def select_random(timetable: Timetable) -> Self:  # type: ignore
        return FilledTimetable(
            selected_days=[SelectedDay.select_random(day) for day in timetable.days]
        )

    def variable_len(self):
        return sum(day.variable_len() for day in self.selected_days)

    def param_day_iter(
        self, param: list[float]
    ) -> Iterator[tuple[SelectedDay, list[float]]]:
        curr_amount_index = 0

        for day in self.selected_days:
            next_index = curr_amount_index + day.variable_len()
            yield day, param[curr_amount_index:next_index]
            curr_amount_index = next_index

    def product_usage(self, param: list[float]) -> dict[ProductInfo, float]:
        product_usage: dict[ProductInfo, float] = {}
        for day, lparam in self.param_day_iter(param):
            day.add_product_usage(lparam, product_usage)
        return product_usage

    def badness(self, amount_variables: list[float]) -> float:
        product_usage: dict[ProductInfo, float] = self.product_usage(amount_variables)

        df = 0
        for day, param in self.param_day_iter(amount_variables):
            df += day.calculate_deficiency(param)

        # print(f"deficiency: {df}")

        for product, usage in product_usage.items():
            rest = (usage / product.weight) % 1

            if usage / product.weight > 0.5:
                rest_issue = np.exp(-((rest - 0.5) ** 2))
            else:
                rest_issue = 1
            # - 3 * rest * np.exp(-3 * rest**2)

            df += rest_issue * 300_000
            cost_issue = 100 * np.ceil(usage) * product.cost / product.weight
            df += cost_issue
            # print(f"rest, cost: {rest_issue} {cost_issue}")

        return df

    def find_optimal(self):
        size = self.variable_len()
        params = np.full(size, 50.0)
        last_badness = float("inf")
        for _ in range(100):
            # badness = self.badness(params)
            var_grad = grad(self.badness)(params)
            delta = var_grad * 0.1  # badness / var_grad
            if np.linalg.norm(delta) > 1000:
                delta /= np.linalg.norm(delta) / 1000
            params = np.maximum(params - delta, 50)
            # print(self.badness(params))
        # print("-" * 50)
        for _ in range(100):
            badness = self.badness(params)
            var_grad = grad(self.badness)(params)
            delta = 0.1 * badness / var_grad
            if np.linalg.norm(delta) > 100:
                delta /= np.linalg.norm(delta) / 100
            params = np.maximum(params - delta, 50)
            # print(badness)

            # print(badness, self.badness(params))
        return params

    def print_with_params(self, param: list[float]):
        param_c = 0
        for day, dparam in self.param_day_iter(param):
            print(day.day.name, end=": ")
            print(
                day.calculate_food_value(dparam),
                "/",
                day.needed_food_value(),
            )
            for meal in day.selected_meals:
                print(
                    meal.meal.needed_calories(),
                    meal.food_value(param[param_c : (param_c + meal.len())]),
                )

                for i, p in enumerate(meal.selected_products):
                    if i in meal.fitted_products:
                        size = param[param_c]
                        param_c += 1
                    else:
                        size = p.get_portion_size()
                        assert size is not None
                        size *= meal.meal.people

                    cprint(f"{p.name} {round(size, 3)}", "green", end=", ")

                print()
        print("----")
        for product, amount in self.product_usage(param).items():
            print(product.name, amount, round(amount / product.weight, 2))


products: list[ProductInfo] = []
for item in data:
    products.extend(expand_product(item, data[item]))

n_people = 0


def set_people(n: int):
    global n_people
    n_people = n


def skip(_): ...


print(products)


def get_product_by_type(food_type: str):
    if food_type.startswith("!"):
        r = list(filter(lambda p: food_type[1:].lower() in p.name.lower(), products))
    else:
        r = list(filter(lambda p: food_type in p.types, products))
    if len(r) == 0:
        raise ValueError(f"{food_type} not found")
    return r


t_meal_timetable: list[Day] = []
for day in timetable:
    meal_day: list[Meal] = []
    for meal in timetable[day]:
        if meal[0] == "=":
            eval(meal[1:])
            continue

        percent, food_types = split_strip(meal, spl="%")
        food_types = split_strip(food_types)
        meal = Meal(
            day=day,
            people=n_people,
            calories_ratio=float(percent) / 100,
            food_types=food_types,
        )
        meal_day.append(meal)
    day = Day(day, meal_day)
    t_meal_timetable.append(day)

meal_timetable = Timetable(days=t_meal_timetable)

selected_t = FilledTimetable.select_random(meal_timetable)
params = selected_t.find_optimal()
selected_t.print_with_params(params)

# mcount = 0
# for meal in meal_timetable.meals:
#    mcount += 1
#    for ft in meal.food_types:
#        print(meal.day, mcount, choice(get_product_by_type(ft)).name)
