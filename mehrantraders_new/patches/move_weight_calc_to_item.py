import json

import frappe
from frappe.modules.utils import sync_customizations

# Quotation Item fields that now live on Item (base is computed there)
QUOTATION_ITEM_FIELDS_TO_REMOVE = [
	"width",
	"length",
	"thickness",
	"weight_calc_col_break",
	"density",
	"foot",
	"meter",
]


def execute():
	# Item fields (width, length, thickness, density, base, foot, meter) and the
	# Quotation Item base field are defined in custom/*.json; sync them now so
	# the backfill below can use them (migrate syncs customizations after patches).
	sync_customizations("mehrantraders_new")

	for fieldname in QUOTATION_ITEM_FIELDS_TO_REMOVE:
		name = f"Quotation Item-{fieldname}"
		if frappe.db.exists("Custom Field", name):
			frappe.delete_doc("Custom Field", name, force=True)

	for fieldname, after in (("tolerance", "base"), ("custom_selling_uom", "tolerance")):
		name = f"Quotation Item-{fieldname}"
		if frappe.db.exists("Custom Field", name):
			frappe.db.set_value("Custom Field", name, "insert_after", after)

	fix_quotation_item_field_order()

	# fill base for existing items
	for item in frappe.get_all(
		"Item",
		filters={"width": ["!=", 0]},
		fields=["name", "width", "length", "thickness", "density"],
	):
		base = (item.width or 0) * (item.length or 0) * (item.thickness or 0) * (item.density or 0)
		frappe.db.set_value("Item", item.name, "base", base, update_modified=False)

	frappe.clear_cache(doctype="Item")
	frappe.clear_cache(doctype="Quotation Item")


def fix_quotation_item_field_order():
	ps = frappe.db.get_value(
		"Property Setter",
		{"doc_type": "Quotation Item", "property": "field_order"},
		["name", "value"],
		as_dict=True,
	)
	if not ps:
		return
	order = [f for f in json.loads(ps.value) if f and f not in QUOTATION_ITEM_FIELDS_TO_REMOVE]
	for fieldname, after in (("base", "qty_pcs"), ("custom_selling_uom", "tolerance")):
		if fieldname in order:
			order.remove(fieldname)
		order.insert(order.index(after) + 1, fieldname)
	frappe.db.set_value("Property Setter", ps.name, "value", json.dumps(order))
