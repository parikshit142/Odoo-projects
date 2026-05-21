# -*- coding: utf-8 -*-
from odoo import models, fields,api,_

class ExpensifyWorkspaces(models.Model):
    _name = 'expensify.workspaces'
    _description = 'Expensify Workspaces'
    _rec_name = ''

    company_id = fields.Many2one(
        'res.company',
        string="Company",
        required=True,
        index=True
    )

    policy = fields.Char(
        string="Policy ID",
        required=True,
        index=True
    )

    Workspace= fields.Char(string="Workspace Name")

    @api.depends('company_id.name', 'policy')
    def _compute_display_name(self):
        for record in self:
            # Check if fields are set to avoid "False - False" display
            if record.company_id and record.policy:
                record.display_name = f"{record.company_id.name} | {record.policy}"
            elif record.policy:
                record.display_name = record.policy
            else:
                record.display_name = _("New Workspace")

    _sql_constraints = [
        (
            'uniq_company_policy',
            'unique(company_id, policy)',
            'Workspace with this Company and Policy already exists!'
        )
    ]



