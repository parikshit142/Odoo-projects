# -*- coding: utf-8 -*-
from odoo import models, fields

class ExpensifyAccountMapping(models.Model):
    _name = 'expensify.account.mapping'
    _description = 'Expensify Account Mapping'

    category = fields.Char(string="Category", required=True)
    code = fields.Char(string="Code", required=True)
