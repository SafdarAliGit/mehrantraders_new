// Delivery Note Item: compare the actual weight (qty, e.g. from "Get Weight") with the selling qty.
//
//  selling_qty               = qty_pcs * weight per piece
//  weight_difference         = qty - selling_qty
//  weight_difference_percent = weight_difference * 100 / qty
//
//  Weight per piece: weight_per_unit, except for items outside the "Sheets" group sold by
//  Foot or Meter, which use foot / meter.
//
//  qty itself is never changed here. The server recalculates these values and blocks submit
//  when the tolerance is exceeded: keep in sync with mehrantraders_new/delivery_note.py.

(function () {
	const TRIGGER_FIELDS = ["qty", "qty_pcs", "weight_per_unit", "foot", "meter", "custom_selling_uom"];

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

	function get_weight_per_piece(row, sheet_groups) {
		if (!sheet_groups.has(row.item_group)) {
			if (row.custom_selling_uom === "Foot") return flt(row.foot);
			if (row.custom_selling_uom === "Meter") return flt(row.meter);
		}
		return flt(row.weight_per_unit);
	}

	async function set_weight_difference(frm, cdt, cdn) {
		const sheet_groups = await get_sheet_groups();
		const row = locals[cdt] && locals[cdt][cdn]; // read after awaiting, row may have changed
		if (!row || frm.doc.docstatus !== 0) return;

		let selling_qty = 0;
		let difference = 0;
		let percent = 0;
		if (!frm.doc.is_return) {
			selling_qty = flt(
				flt(row.qty_pcs) * get_weight_per_piece(row, sheet_groups),
				precision("selling_qty", row)
			);
		}
		if (selling_qty) {
			difference = flt(flt(row.qty) - selling_qty, precision("weight_difference", row));
			if (flt(row.qty)) {
				percent = flt((difference * 100) / flt(row.qty), precision("weight_difference_percent", row));
			}
		}

		await frappe.model.set_value(cdt, cdn, {
			selling_qty: selling_qty,
			weight_difference: difference,
			weight_difference_percent: percent,
		});
	}

	const handlers = {
		item_code(frm, cdt, cdn) {
			// wait for ERPNext's item details / fetch_from to populate the row
			frappe.after_ajax(() => set_weight_difference(frm, cdt, cdn));
		},
	};
	TRIGGER_FIELDS.forEach((f) => (handlers[f] = set_weight_difference));

	frappe.ui.form.on("Delivery Note Item", handlers);
})();
