# -*- coding: utf-8 -*-
from odoo import models, fields

class ExpensifyExpense(models.Model):
    _name = 'expensify.expense'
    _description = 'Expensify Expense'
    _rec_name = 'transaction_id'
    # _order = 'transaction_date desc'

    company_id = fields.Many2one(
        'res.company',
        required=True,
        default=lambda self: self.env.company,
        index=True
    )

    working_id = fields.Many2one(
        'expensify.working',
        ondelete='cascade',
        index=True
    )

    batch_id = fields.Many2one(
        'expensify.batch',
        index=True,
    ondelete = 'cascade',
    )

    transaction_id = fields.Char(required=True, index=True)
    report_id = fields.Char(index=True)

    # ✅ KEEP RAW POLICY STRING
    policy_id = fields.Char(string="Policy ID", index=True)

    # ✅ NEW FIELD (IMPORTANT)
    workspace_id = fields.Many2one(
        'expensify.workspaces',
        string='Workspace',
        index=True
    )

    merchant = fields.Char()
    description = fields.Char()
    gl_account_id = fields.Many2one(
        'account.account',
        string="GL Account",
        domain="[('account_type', '=', 'expense')]",
        help="Select only Expense type accounts"
    )

    approval_date = fields.Datetime(index=True)
    reimbursement_date = fields.Datetime()
    workspace = fields.Char(index=True)
    report_status = fields.Char()

    department_id = fields.Many2one(
        'account.analytic.account',
        string="Department",
        ondelete='set null'
    )

    amount = fields.Float()
    currency = fields.Char(default='USD')

    journal_entry_id = fields.Many2one('account.move', readonly=True)

    state = fields.Selection(
        [('draft', 'Fetched'), ('posted', 'Journal Created'), ('error', 'Error')],
        default='draft'
    )

    is_category_a_posted = fields.Boolean(
        string="Category A Posted",
        default=False
    )

    is_category_b_posted = fields.Boolean(
        string="Category B Posted",
        default=False
    )

class ExpensifyFailedExpense(models.Model):
    _name = 'expensify.failed.expense'
    _description = 'Failed Expensify Expense'

    batch_id = fields.Many2one('expensify.batch', string="Batch", required=True, ondelete='cascade')
    expense_id = fields.Many2one('expensify.expense', string="Expense")
    category = fields.Selection([('A', 'Category A'), ('B', 'Category B')], string="Category")
    reason = fields.Text(string="Failure Reason")


