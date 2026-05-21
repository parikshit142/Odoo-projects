from odoo import fields,models

class ExpensifyMannualSync(models.TransientModel):
    _name = 'expensify.manual.sync'
    _description = 'Expensify Manual Sync'


    config_id = fields.Many2one('expensify.working',string='Expensify Working', required=True)
    date_from = fields.Date(string='Start Date',required=True)
    date_to = fields.Date(string='End Date',required=True)

    def action_sync(self):
        self.ensure_one()

        start = fields.Date.to_string(self.date_from)
        end = fields.Date.to_string(self.date_to)

        # call config with date range
        return self.config_id.action_create_journal_entry(
            start_date=start,
            end_date=end
        )



