import json

import frappe

# Item.base / Quotation Item.base custom fields are replaced by the standard
# weight_per_unit field, moved into the Weight Calculation section.
DOCTYPES = ("Item", "Quotation Item")


def execute():
	for doctype in DOCTYPES:
		if frappe.db.has_column(doctype, "base"):
			frappe.db.sql(
				f"update `tab{doctype}` set weight_per_unit = base where ifnull(base, 0) != 0"
			)

		custom_field = f"{doctype}-base"
		if frappe.db.exists("Custom Field", custom_field):
			frappe.delete_doc("Custom Field", custom_field, force=True)

		frappe.db.set_value(
			"Custom Field",
			{"dt": doctype, "insert_after": "base"},
			"insert_after",
			"weight_per_unit",
		)

		ps = frappe.db.get_value(
			"Property Setter",
			{"doc_type": doctype, "property": "field_order"},
			["name", "value"],
			as_dict=True,
		)
		if ps:
			order = [f for f in json.loads(ps.value) if f != "weight_per_unit"]
			if "base" in order:
				order[order.index("base")] = "weight_per_unit"
			frappe.db.set_value("Property Setter", ps.name, "value", json.dumps(order))

		frappe.clear_cache(doctype=doctype)
