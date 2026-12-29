from decimal import Decimal, ROUND_HALF_UP


def _q2(value: Decimal) -> Decimal:
    return value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def calculate_unit_economics(
    *,
    supplier_product_cost: Decimal,
    transport_cost: Decimal,
    packaging_cost: Decimal,
    handling_labour_cost: Decimal,
    payment_charges: Decimal,
    expected_losses_cost: Decimal,
    other_variable_costs: Decimal,
    saleable_quantity: Decimal,
    selling_price_per_unit: Decimal,
) -> dict[str, Decimal | bool]:
    if saleable_quantity <= 0:
        raise ValueError("Saleable quantity must be greater than zero.")
    if selling_price_per_unit < 0:
        raise ValueError("Selling price per unit cannot be negative.")

    total_variable_cost = _q2(
        supplier_product_cost
        + transport_cost
        + packaging_cost
        + handling_labour_cost
        + payment_charges
        + expected_losses_cost
        + other_variable_costs
    )
    unit_variable_cost = _q2(total_variable_cost / saleable_quantity)
    contribution_per_unit = _q2(selling_price_per_unit - unit_variable_cost)
    expected_revenue = _q2(selling_price_per_unit * saleable_quantity)
    expected_contribution = _q2(expected_revenue - total_variable_cost)

    return {
        "total_variable_cost": total_variable_cost,
        "unit_variable_cost": unit_variable_cost,
        "contribution_per_unit": contribution_per_unit,
        "expected_revenue": expected_revenue,
        "expected_contribution": expected_contribution,
        "is_negative_contribution": expected_contribution < 0 or contribution_per_unit < 0,
    }
