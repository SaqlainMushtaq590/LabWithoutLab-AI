def calculate_budget(experiment):
    """
    Teacher ke materials ka kul kharcha nikalta hai aur budget se compare karta hai.

    Input:  ExperimentRequest (backend/schemas.py)
    Output: dictionary jisme items, total_cost, remaining_budget,
            exceeded_by, is_within_budget aur materials_without_cost hon.
    """

    items = []
    materials_without_cost = []
    total_cost = 0.0

    for material in experiment.materials:
        # Har material ka total = quantity x unit cost
        line_total = round(
            material.quantity * material.estimated_unit_cost_pkr, 2
        )

        items.append({
            "name": material.name,
            "quantity": material.quantity,
            "unit": material.unit,
            "unit_cost": material.estimated_unit_cost_pkr,
            "line_total": line_total,
        })

        total_cost += line_total

        # Cost 0 hai: ya teacher cost likhna bhool gaya, ya cheez muft hai.
        # Hum faisla nahi karte, sirf list me daal kar warning dete hain.
        if material.estimated_unit_cost_pkr == 0:
            materials_without_cost.append(material.name)

    total_cost = round(total_cost, 2)
    difference = round(experiment.budget - total_cost, 2)

    return {
        "items": items,
        "total_cost": total_cost,
        "budget": experiment.budget,
        "remaining_budget": max(difference, 0.0),
        "exceeded_by": max(-difference, 0.0),
        "is_within_budget": total_cost <= experiment.budget,
        "materials_without_cost": materials_without_cost,
    }