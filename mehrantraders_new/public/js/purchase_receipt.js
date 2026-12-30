// Purchase Receipt Item: compare the actual weight (qty, e.g. from "Get Weight") with the purchase qty.
//
//  purchase_qty              = qty_pcs * weight per piece
//  weight_difference         = qty - purchase_qty
//  weight_difference_percent = weight_difference * 100 / qty
//
//  Weight per piece: weight_per_unit, except for items outside the "Sheets" group bought by
//  Foot or Meter, which use foot / meter.
//
//  qty itself is never changed by this calculation. The server recalculates these values and
//  blocks submit when the tolerance is exceeded: keep in sync with
//  mehrantraders_new/purchase_receipt.py.

(function () {
	const TRIGGER_FIELDS = ["qty", "qty_pcs", "weight_per_unit", "foot", "meter", "purchase_uom"];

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
			if (row.purchase_uom === "Foot") return flt(row.foot);
			if (row.purchase_uom === "Meter") return flt(row.meter);
		}
		return flt(row.weight_per_unit);
	}

	async function set_weight_difference(frm, cdt, cdn) {
		const sheet_groups = await get_sheet_groups();
		const row = locals[cdt] && locals[cdt][cdn]; // read after awaiting, row may have changed
		if (!row || frm.doc.docstatus !== 0) return;

		let purchase_qty = 0;
		let difference = 0;
		let percent = 0;
		if (!frm.doc.is_return) {
			purchase_qty = flt(
				flt(row.qty_pcs) * get_weight_per_piece(row, sheet_groups),
				precision("purchase_qty", row)
			);
		}
		if (purchase_qty) {
			difference = flt(flt(row.qty) - purchase_qty, precision("weight_difference", row));
			if (flt(row.qty)) {
				percent = flt((difference * 100) / flt(row.qty), precision("weight_difference_percent", row));
			}
		}

		await frappe.model.set_value(cdt, cdn, {
			purchase_qty: purchase_qty,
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

	frappe.ui.form.on("Purchase Receipt Item", handlers);
})();

// "Get Weight" button: read the serial scale into the row's qty.
// Same behaviour as Delivery Note Item, see weight_scale/public/js/serialreader.js.
//
// That script keeps the port open for as long as the page lives. A port can only be opened
// once, so here it is closed after each reading to leave it free for Delivery Note.
(function () {
	if (!("serial" in navigator)) return;

	let port = null; // kept after closing, so the port is only asked for once
	let reading = false;
	let active_row = null; // row waiting for a weight

	// accepts only "+" values
	function parse_weight(data) {
		const match = data.match(/\+(\d+(\.\d+)?)/);
		return match ? parseFloat(match[1]) : 0;
	}

	async function read_weight() {
		const decoder = new TextDecoderStream();
		const closed = port.readable.pipeTo(decoder.writable).catch(() => {});
		const reader = decoder.readable.getReader();
		try {
			while (true) {
				const { value, done } = await reader.read();
				if (done) return 0;
				const weight = parse_weight(value);
				if (weight > 0) return weight;
			}
		} finally {
			await reader.cancel().catch(() => {});
			await closed;
		}
	}

	async function get_weight(frm, cdt, cdn) {
		active_row = { cdt, cdn };
		if (reading) return; // the pending reading goes to the row clicked last

		reading = true;
		let opened = false;
		try {
			port = port || (await navigator.serial.requestPort());
			await port.open({ baudRate: 9600 });
			opened = true;

			const weight = await read_weight();
			const { cdt, cdn } = active_row;
			if (weight && locals[cdt] && locals[cdt][cdn]) {
				frappe.model.set_value(cdt, cdn, "qty", flt(weight / 1000, 2));
			}
		} catch (error) {
			if (error.name === "InvalidStateError") {
				frappe.msgprint(
					__("The scale is already in use by another form. Reload the page and try again.")
				);
			} else if (error.name !== "NotFoundError") {
				// NotFoundError: user closed the port chooser
				console.error(error);
			}
			if (!opened) port = null; // ask for the port again on the next click
		} finally {
			if (opened) await port.close().catch(() => (port = null));
			reading = false;
		}
	}

	frappe.ui.form.on("Purchase Receipt Item", { custom_get_weight: get_weight });
})();
