import frappe
from frappe.model.document import Document
from frappe.utils import flt, getdate, now_datetime, today


APPROVER_ROLES = {"Stock Manager", "Warehouse Manager", "System Manager"}


class WMSMonthlyConsumableAllocation(Document):
    def before_insert(self):
        if not self.allocation_date:
            self.allocation_date = today()
        if not self.status:
            self.status = "Draft"

    def validate(self):
        if not self.engineer:
            frappe.throw("Select the engineer receiving the consumables.")
        if not self.month_start or getdate(self.month_start).day != 1:
            frappe.throw("Allocation Month must be the first day of the month.")
        if self.allocation_type not in ("Initial Monthly Allocation", "Additional Allocation"):
            frappe.throw("Select Initial Monthly Allocation or Additional Allocation.")
        if self.allocation_type == "Additional Allocation" and not (self.reason or "").strip():
            frappe.throw("Enter a reason for the additional allocation.")
        if not self.items:
            frappe.throw("Add at least one consumable item.")
        for row in self.items:
            if flt(row.qty) <= 0:
                frappe.throw(f"Quantity must be greater than zero for {row.item_code}.")
            if not frappe.db.get_value("Item", row.item_code, "is_stock_item"):
                frappe.throw(f"{row.item_code} must be a stock Item to transfer it to Field Issued.")
            if not row.uom:
                row.uom = frappe.db.get_value("Item", row.item_code, "stock_uom")
            if not row.uom:
                frappe.throw(f"Set a Stock UOM for Item {row.item_code}.")
        if self.allocation_type == "Initial Monthly Allocation":
            existing = frappe.db.exists(
                self.doctype,
                {"engineer": self.engineer, "month_start": self.month_start,
                 "allocation_type": "Initial Monthly Allocation", "docstatus": ["!=", 2],
                 "name": ["!=", self.name or ""]},
            )
            if existing:
                frappe.throw(f"Initial monthly allocation {existing} already exists for this engineer and month.")
        if self.docstatus == 1 and self.allocation_type == "Initial Monthly Allocation":
            if self.status != "Approved" or not self.approved_by:
                frappe.throw("A Stock Manager or Warehouse Manager must approve the initial allocation before submission.")

    @frappe.whitelist()
    def approve_initial_allocation(self):
        if self.docstatus != 0:
            frappe.throw("Only a draft allocation can be approved.")
        if self.allocation_type != "Initial Monthly Allocation":
            frappe.throw("Only initial monthly allocations require approval.")
        if not set(frappe.get_roles()).intersection(APPROVER_ROLES):
            frappe.throw("Only a Stock Manager or Warehouse Manager can approve this allocation.")
        if self.owner == frappe.session.user and "System Manager" not in frappe.get_roles():
            frappe.throw("The person who created this allocation cannot approve it. Ask another manager.")
        self.status = "Approved"
        self.approved_by = frappe.session.user
        self.approved_on = now_datetime()
        self.save(ignore_permissions=True)
        return self.as_dict()

    def on_submit(self):
        settings = frappe.get_single("WMS Settings")
        source = settings.main_warehouse
        target = settings.field_issued_warehouse
        company = settings.company
        if not source or not target or not company:
            frappe.throw("Set Company, Main Warehouse and Field Issued Warehouse in WMS Settings.")
        if source == target:
            frappe.throw("Main Warehouse and Field Issued Warehouse must be different.")
        from synarete_wms.synarete_wms.utils.stock import create_material_transfer
        entry = create_material_transfer(
            items=[{"item_code": row.item_code, "qty": row.qty, "uom": row.uom} for row in self.items],
            source_warehouse=source,
            target_warehouse=target,
            company=company,
            reference_doctype=self.doctype,
            reference_name=self.name,
            engineer=self.engineer,
            site=None,
        )
        self.db_set("stock_entry", entry.name, update_modified=False)
        self.db_set("status", "Issued", update_modified=False)

    def on_cancel(self):
        if self.stock_entry:
            from synarete_wms.synarete_wms.utils.stock import cancel_linked_stock_entry
            cancel_linked_stock_entry(self.stock_entry)
        self.db_set("status", "Cancelled", update_modified=False)
