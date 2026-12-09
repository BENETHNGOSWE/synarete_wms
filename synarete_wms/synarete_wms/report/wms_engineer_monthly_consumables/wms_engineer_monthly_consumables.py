import frappe
from frappe import _
from frappe.utils import add_months, getdate


def execute(filters=None):
    filters = frappe._dict(filters or {})
    if not filters.get("engineer") or not filters.get("month_start"):
        return [], []
    month = getdate(filters.month_start)
    if month.day != 1:
        frappe.throw(_("Month must be the first day of the month."))
    next_month = add_months(month, 1)
    columns = [
        {"fieldname":"item_code","label":_("Item"),"fieldtype":"Link","options":"Item","width":140},
        {"fieldname":"item_name","label":_("Item Name"),"fieldtype":"Data","width":180},
        {"fieldname":"uom","label":_("UOM"),"fieldtype":"Link","options":"UOM","width":75},
        {"fieldname":"initial_qty","label":_("Initial Allocation"),"fieldtype":"Float","width":125},
        {"fieldname":"additional_qty","label":_("Additional Allocation"),"fieldtype":"Float","width":135},
        {"fieldname":"monthly_total","label":_("Monthly Total"),"fieldtype":"Float","width":115},
        {"fieldname":"transactions","label":_("Issue Dates / Additional Reasons"),"fieldtype":"Data","width":300},
    ]
    rows = frappe.db.sql("""
        SELECT a.name, a.allocation_date, a.allocation_type, a.reason,
               i.item_code, i.item_name, i.uom, i.qty
        FROM `tabWMS Monthly Consumable Allocation` a
        INNER JOIN `tabWMS Monthly Consumable Allocation Item` i ON i.parent=a.name
        WHERE a.docstatus=1 AND a.engineer=%s AND a.month_start=%s
        ORDER BY a.allocation_date, a.name, i.idx
    """, (filters.engineer, month), as_dict=True)
    totals = {}
    for r in rows:
        x = totals.setdefault(r.item_code, {"item_code":r.item_code,"item_name":r.item_name,"uom":r.uom,"initial_qty":0,"additional_qty":0,"details":[]})
        x["initial_qty" if r.allocation_type == "Initial Monthly Allocation" else "additional_qty"] += r.qty
        detail = f"{r.allocation_date}: {r.qty} {r.uom} ({r.allocation_type})"
        if r.allocation_type == "Additional Allocation" and r.reason:
            detail += f" — {r.reason}"
        x["details"].append(detail)
    data=[]
    for x in totals.values():
        data.append({"item_code":x["item_code"],"item_name":x["item_name"],"uom":x["uom"],"initial_qty":x["initial_qty"],"additional_qty":x["additional_qty"],"monthly_total":x["initial_qty"]+x["additional_qty"],"transactions":"; ".join(x["details"])})
    return columns, data
