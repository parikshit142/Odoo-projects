# -*- coding: utf-8 -*-
{
    'name': 'Odoo Expensify Integration',
    'version': '1.1',
    'summary': 'Integration between Odoo and Expensify to import journal entries automatically',
    'description': """
Odoo Expensify Integration
==========================
Step 1: Configuration Module

This module allows Odoo users to configure Expensify API credentials, 
test the connection, and prepare the system for automated or manual 
import of journal entries from Expensify.
    """,
    'author': 'Your Name',
    'category': 'Accounting/Integration',
    'depends': ['base','account','mail','analytic',
    ],
    'data': [
        'security/ir.model.access.csv',
        'views/expensify_config_views.xml',
        'views/expensify_working_views.xml',
        'views/expensify_workspace.xml',
        'wizard/expensify_manual_sync.xml',
        'views/expensify_mapping_views.xml',
        'views/expensify_expense_views.xml',
        'views/account_move_view.xml',
        'views/res_company.xml'
    ],
    'application': True,
    'installable': True,
    'license': 'LGPL-3',
}
