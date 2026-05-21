# -*- coding: utf-8 -*-
from odoo import models, fields, api, _
from odoo.exceptions import UserError
import requests

# ==========================================================
# 1. EXPENSIFY CONFIGURATION MODEL
# ==========================================================
class ExpensifyIntegrationConfig(models.Model):
    _name = 'expensify.integration.config'
    _description = 'Expensify Integration Configuration'
    # _rec_name = 'email' # Tree view will use email as main record identifier

    email = fields.Char(string='Email')
    password = fields.Char(string='Password', password=True)
    report = fields.Char(string='Report id')
    partnerUserID = fields.Char(string="Partner User ID")
    partnerUserSecret = fields.Char(string="Partner User Secret")

# ==========================================================
# 2. BREX CONFIGURATION MODEL
# ==========================================================
class BrexIntegrationConfig(models.Model):
    _name = 'brex.integration.config' # NEW unique model name
    _description = 'Brex Integration Configuration'
    # _rec_name = 'email'

    email = fields.Char(string='Email')
    password = fields.Char(string='Password', password=True)
    token = fields.Char(string="Token")

# Note: The 'integration_type' field is now obsolete and removed.