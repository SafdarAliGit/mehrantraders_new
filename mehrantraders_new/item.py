from frappe.utils import flt


def calculate_base(doc, method=None):
	"""Item base = Width × Length × Thickness × Density (used for coil qty calculation)."""
	doc.base = flt(doc.width) * flt(doc.length) * flt(doc.thickness) * flt(doc.density)
