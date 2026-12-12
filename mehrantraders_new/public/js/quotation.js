// Quotation Item: calculate qty from Qty (pcs).
//
//  Item group is "Sheets" or a descendant of it:
//      qty = weight_per_unit * qty_pcs * (1 + tolerance/100)
//      (weight_per_unit = W * L * T * Density, computed on the Item and fetched into the row)
//
//  Any other item group:
//      Selling UOM = Foot  -> qty = foot  * qty_pcs * (1 + tolerance/100)
//      Selling UOM = Meter -> qty = meter * qty_pcs * (1 + tolerance/100)
//
//  If qty_pcs or the multiplier (weight_per_unit / foot / meter) is empty or 0,
//  qty is left as entered.

(function () {
	const TRIGGER_FIELDS = [
		"qty_pcs", "tolerance", "foot", "meter", "custom_selling_uom", "weight_per_unit",
	];

	let sheet_groups_promise = null;
	function get_sheet_groups() {
		if (!sheet_groups_promise) {
			sheet_groups_promise = frappe
				.xcall("mehrantraders_new.api.get_sheet_item_groups")
				.then((groups) => new Set(groups || []))
				.catch(() => {
					sheet_groups_promise = null;
					return new Set();
				});
		}
		return sheet_groups_promise;
	}

	async function get_item_group(row) {
		if (row.item_group) return row.item_group;
		if (!row.item_code) return null;
		const r = await frappe.db.get_value("Item", row.item_code, "item_group");
		return r && r.message ? r.message.item_group : null;
	}

	function get_multiplier(row, is_sheet) {
		if (is_sheet) return flt(row.weight_per_unit);
		if (row.custom_selling_uom === "Foot") return flt(row.foot);
		if (row.custom_selling_uom === "Meter") return flt(row.meter);
		return 0;
	}

	async function calculate_quotation_qty(frm, cdt, cdn) {
		let row = locals[cdt][cdn];
		if (!row || !row.item_code) return;

		const [sheet_groups, item_group] = await Promise.all([get_sheet_groups(), get_item_group(row)]);
		row = locals[cdt][cdn]; // row may have changed while awaiting
		if (!row || !item_group) return;

		const multiplier = get_multiplier(row, sheet_groups.has(item_group));
		if (!multiplier || !flt(row.qty_pcs)) return;

		const qty = flt(
			multiplier * flt(row.qty_pcs) * (1 + flt(row.tolerance) / 100),
			precision("qty", row)
		);
		if (qty !== flt(row.qty)) {
			await frappe.model.set_value(cdt, cdn, "qty", qty);
		}
	}

	const handlers = {
		item_code(frm, cdt, cdn) {
			// wait for ERPNext's item details / fetch_from (item_group, foot, meter,
			// weight_per_unit) so our qty isn't overwritten
			frappe.after_ajax(() => calculate_quotation_qty(frm, cdt, cdn));
		},
	};
	TRIGGER_FIELDS.forEach((f) => (handlers[f] = calculate_quotation_qty));

	frappe.ui.form.on("Quotation Item", handlers);

	window.mehrantraders_new = Object.assign(window.mehrantraders_new || {}, {
		calculate_quotation_qty,
	});
})();
