from odoo import fields,models,api

class ResCompany(models.Model):
    _inherit = 'res.company'

    expensify_policy_id = fields.Char(string="Policy ID")
