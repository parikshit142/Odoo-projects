from odoo import models, fields

class AccountMove(models.Model):
    _inherit = 'account.move'

    is_expensify_journal = fields.Boolean(
        string='Journal Expensify',
        default=False,
        readonly=True,
        help="Checks if this entry came from Expensify"
    )
