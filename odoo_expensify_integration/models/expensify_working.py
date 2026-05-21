# -*- coding: utf-8 -*-
from odoo import models, fields, api, _
from odoo.exceptions import UserError
from datetime import datetime
import requests
import csv
import io
import base64
import json
import logging

_logger = logging.getLogger(__name__)

# -------------------------------------------------------------------------
# Expensify CSV Template (FINAL)
# -------------------------------------------------------------------------
EXPENSIFY_TEMPLATE = """<#if addHeader == true>
Transaction ID,Merchant,Amount,Description,GL Code,Report ID,Approval Date,Reimbursement Date,Workspace,Report Status,Department,Policy ID<#lt>
</#if>

<#list reports as report>
  <#list report.transactionList as expense>
${expense.transactionID},<#t>
${expense.merchant},<#t>
${expense.amount},<#t>
${expense.comment},<#t>
${expense.categoryGlCode},<#t>
${report.reportID},<#t>
${report.approved},<#t>
${report.reimbursed},<#t>
${report.policyName},<#t>
${report.status},<#t>
${report.employeeCustomField1?has_content?then(report.employeeCustomField1, '')},<#t>
${report.policyID}<#lt>
  </#list>
</#list>
"""


# -------------------------------------------------------------------------
# Batch Model
# -------------------------------------------------------------------------
class ExpensifyBatch(models.Model):
    _name = 'expensify.batch'
    _description = 'Expensify Expense Batch'
    _inherit = ['mail.thread', 'mail.activity.mixin']  # Ye line add karein
    _order = 'start_date desc'
    _rec_name='name'

    name = fields.Char(string='Batch Name', compute='_compute_name', store=True)
    start_date = fields.Datetime(string='Start Date', required=True)
    end_date = fields.Datetime(string='End Date', required=True)
    expense_ids = fields.One2many('expensify.expense', 'batch_id', string='Expenses')
    state = fields.Selection([
        ('draft', 'Draft'),
        ('posted', 'Posted'),  # <--- ADD THIS LINE
    ], default='draft', tracking=True)
    failed_expense_ids = fields.One2many('expensify.failed.expense', 'batch_id', string="Failed Expenses")


    def _compute_name(self):
        for rec in self:
            rec.name = f"Batch: {rec.start_date.date()} - {rec.end_date.date()}"

    # Post all expenses in batch
    def action_post_batch(self):
        self.ensure_one()
        for exp in self.expense_ids:
            if exp.state == 'draft':
                self.env['expensify.working'].action_create_journal_entry_for_expense(exp)
        self.state = 'posted'



    # def action_post_jurnol(self):
    #     """ Creates Journal Entries per Expense based on Approval/Reimbursement dates
    #         WITHOUT changing existing accounting behavior
    #     """
    #     self.ensure_one()
    #     print(f"\n>>> STARTING POSTING FOR BATCH: {self.name} (ID: {self.id})")
    #
    #     if not self.expense_ids:
    #         raise UserError(_("There are no expenses in this batch to post."))
    #
    #     if self.state == 'posted':
    #         raise UserError(_("This batch has already been posted."))
    #
    #     posted_count = 0
    #
    #     for exp in self.expense_ids:
    #
    #         # 🔒 Already processed fully
    #         if exp.is_category_a_posted and exp.is_category_b_posted:
    #             continue
    #
    #         # ==================================================
    #         # CATEGORY A – EXPENSE JE (Approval based)
    #         # ==================================================
    #         if (
    #                 exp.report_status in ('Approved', 'Reimbursed')
    #                 and exp.approval_date
    #                 and self.start_date.date() <= exp.approval_date.date() <= self.end_date.date()
    #                 and not exp.is_category_a_posted
    #         ):
    #
    #             try:
    #                 company = exp.company_id
    #
    #                 working_config = self.env['expensify.working'].search([
    #                     ('company_id', '=', company.id)
    #                 ], limit=1)
    #                 if not working_config or not exp.gl_category:
    #                     continue
    #
    #                 ui_journal = working_config.journal_id
    #                 credit_account_id = working_config.credit_account_id.id
    #
    #                 if not ui_journal or not credit_account_id:
    #                     continue
    #
    #                 debit_account_id = self._get_account_from_gl_code(
    #                     exp.gl_category, company
    #                 )
    #
    #                 # Analytic logic (UNCHANGED)
    #                 analytic_distribution = {}
    #                 if exp.department:
    #                     dept_name = exp.department.strip()
    #                     analytic_account = self.env['account.analytic.account'].search([
    #                         ('name', '=', dept_name),
    #                         ('company_id', '=', company.id)
    #                     ], limit=1)
    #
    #                     if not analytic_account:
    #                         plan = self.env['account.analytic.plan'].search([], limit=1)
    #                         if not plan:
    #                             plan = self.env['account.analytic.plan'].create({
    #                                 'name': 'Default Plan'
    #                             })
    #
    #                         analytic_account = self.env['account.analytic.account'].create({
    #                             'name': dept_name,
    #                             'plan_id': plan.id,
    #                             'company_id': company.id,
    #                         })
    #
    #                     analytic_distribution = {str(analytic_account.id): 100}
    #
    #                 line_ids = [
    #                     (0, 0, {
    #                         'name': f"{exp.merchant}: {exp.description or 'Expensify Expense'}",
    #                         'account_id': debit_account_id,
    #                         'debit': exp.amount,
    #                         'credit': 0.0,
    #                         'analytic_distribution': analytic_distribution,
    #                         'company_id': company.id,
    #                     }),
    #                     (0, 0, {
    #                         'name': f"Expensify Ref: {exp.transaction_id}",
    #                         'account_id': credit_account_id,
    #                         'debit': 0.0,
    #                         'credit': exp.amount,
    #                         'company_id': company.id,
    #                     })
    #                 ]
    #
    #                 move = self.env['account.move'].with_company(company).create({
    #                     'move_type': 'entry',
    #                     'journal_id': ui_journal.id,
    #                     'date': fields.Date.today(),
    #                     'ref': self.name,
    #                     'company_id': company.id,
    #                     'is_expensify_journal': True,
    #                     'line_ids': line_ids,
    #                 })
    #                 move.action_post()
    #
    #                 exp.is_category_a_posted = True
    #                 posted_count += 1
    #
    #                 print(f"DEBUG CATEGORY A POSTED: {exp.transaction_id}")
    #
    #             except Exception as e:
    #                 print(f"DEBUG CATEGORY A ERROR {exp.transaction_id}: {str(e)}")
    #
    #         # ==================================================
    #         # CATEGORY B – PAYMENT JE (Reimbursement based)
    #         # ==================================================
    #         if (
    #                 exp.report_status == 'Reimbursed'
    #                 and exp.reimbursement_date
    #                 and self.start_date.date() <= exp.reimbursement_date.date() <= self.end_date.date()
    #                 and not exp.is_category_b_posted
    #         ):
    #
    #             try:
    #                 company = exp.company_id
    #
    #                 working_config = self.env['expensify.working'].search([
    #                     ('company_id', '=', company.id)
    #                 ], limit=1)
    #                 if not working_config or not working_config.credit_bank_id:
    #                     continue
    #
    #                 ui_journal = working_config.journal_id
    #                 debit_account_id = working_config.credit_account_id.id
    #                 credit_account_id = working_config.credit_bank_id.id
    #
    #                 line_ids = [
    #                     (0, 0, {
    #                         'name': f"Expensify Payment: {exp.transaction_id}",
    #                         'account_id': debit_account_id,
    #                         'debit': exp.amount,
    #                         'credit': 0.0,
    #                         'company_id': company.id,
    #                     }),
    #                     (0, 0, {
    #                         'name': f"Bank Payment: {exp.transaction_id}",
    #                         'account_id': credit_account_id,
    #                         'debit': 0.0,
    #                         'credit': exp.amount,
    #                         'company_id': company.id,
    #                     })
    #                 ]
    #
    #                 move = self.env['account.move'].with_company(company).create({
    #                     'move_type': 'entry',
    #                     'journal_id': ui_journal.id,
    #                     'date': fields.Date.today(),
    #                     'ref': self.name,
    #                     'company_id': company.id,
    #                     'is_expensify_journal': True,
    #                     'line_ids': line_ids,
    #                 })
    #                 move.action_post()
    #
    #                 exp.is_category_b_posted = True
    #                 posted_count += 1
    #
    #                 print(f"DEBUG CATEGORY B POSTED: {exp.transaction_id}")
    #
    #             except Exception as e:
    #                 print(f"DEBUG CATEGORY B ERROR {exp.transaction_id}: {str(e)}")
    #
    #     # ✅ Batch state update (UNCHANGED behavior)
    #     if posted_count:
    #         self.write({'state': 'posted'})
    #
    #     return {
    #         'type': 'ir.actions.client',
    #         'tag': 'display_notification',
    #         'params': {
    #             'title': _('Success'),
    #             'message': _(f'{posted_count} Journal Entries created.'),
    #             'type': 'success',
    #             'sticky': False,
    #             'next': {
    #                 'type': 'ir.actions.client',
    #                 'tag': 'reload',
    #             },
    #         }
    #     }

    # def action_post_jurnol(self):
    #     """ Creates Journal Entries per Expense based on Approval/Reimbursement dates
    #         WITHOUT changing existing accounting behavior + Chatter Tracking
    #     """
    #     self.ensure_one()
    #     print(f"\n>>> STARTING POSTING FOR BATCH: {self.name} (ID: {self.id})")
    #
    #     if not self.expense_ids:
    #         raise UserError(_("There are no expenses in this batch to post."))
    #
    #     if self.state == 'posted':
    #         raise UserError(_("This batch has already been posted."))
    #
    #     posted_count = 0
    #     failed_count = 0
    #     error_messages = []  # To track failures for chatter
    #     total_to_process = len(self.expense_ids)
    #
    #     for exp in self.expense_ids:
    #
    #         # 🔒 Already processed fully
    #         if exp.is_category_a_posted and exp.is_category_b_posted:
    #             continue
    #
    #         # ==================================================
    #         # CATEGORY A – EXPENSE JE (Approval based)
    #         # ==================================================
    #         if (
    #                 exp.report_status in ('Approved', 'Reimbursed')
    #                 and exp.approval_date
    #                 and self.start_date.date() <= exp.approval_date.date() <= self.end_date.date()
    #                 and not exp.is_category_a_posted
    #         ):
    #
    #             try:
    #                 company = exp.company_id
    #
    #                 working_config = self.env['expensify.working'].search([
    #                     ('company_id', '=', company.id)
    #                 ], limit=1)
    #                 if not working_config or not exp.gl_category:
    #                     # Logging skip reason in list
    #                     if not exp.gl_category:
    #                         error_messages.append(f"❌ <b>{exp.transaction_id}:</b> GL Category missing (Category A)")
    #                     continue
    #
    #                 ui_journal = working_config.journal_id
    #                 credit_account_id = working_config.credit_account_id.id
    #
    #                 if not ui_journal or not credit_account_id:
    #                     continue
    #
    #                 debit_account_id = self._get_account_from_gl_code(
    #                     exp.gl_category, company
    #                 )
    #
    #                 # Analytic logic (UNCHANGED)
    #                 analytic_distribution = {}
    #                 if exp.department:
    #                     dept_name = exp.department.strip()
    #                     analytic_account = self.env['account.analytic.account'].search([
    #                         ('name', '=', dept_name),
    #                         ('company_id', '=', company.id)
    #                     ], limit=1)
    #
    #                     if not analytic_account:
    #                         plan = self.env['account.analytic.plan'].search([], limit=1)
    #                         if not plan:
    #                             plan = self.env['account.analytic.plan'].create({
    #                                 'name': 'Default Plan'
    #                             })
    #
    #                         analytic_account = self.env['account.analytic.account'].create({
    #                             'name': dept_name,
    #                             'plan_id': plan.id,
    #                             'company_id': company.id,
    #                         })
    #
    #                     analytic_distribution = {str(analytic_account.id): 100}
    #
    #                 line_ids = [
    #                     (0, 0, {
    #                         'name': f"{exp.merchant}: {exp.description or 'Expensify Expense'}",
    #                         'account_id': debit_account_id,
    #                         'debit': exp.amount,
    #                         'credit': 0.0,
    #                         'analytic_distribution': analytic_distribution,
    #                         'company_id': company.id,
    #                     }),
    #                     (0, 0, {
    #                         'name': f"Expensify Ref: {exp.transaction_id}",
    #                         'account_id': credit_account_id,
    #                         'debit': 0.0,
    #                         'credit': exp.amount,
    #                         'company_id': company.id,
    #                     })
    #                 ]
    #
    #                 move = self.env['account.move'].with_company(company).create({
    #                     'move_type': 'entry',
    #                     'journal_id': ui_journal.id,
    #                     'date': fields.Date.today(),
    #                     'ref': self.name,
    #                     'company_id': company.id,
    #                     'is_expensify_journal': True,
    #                     'line_ids': line_ids,
    #                 })
    #                 move.action_post()
    #
    #                 exp.is_category_a_posted = True
    #                 posted_count += 1
    #                 print(f"DEBUG CATEGORY A POSTED: {exp.transaction_id}")
    #
    #             except Exception as e:
    #                 failed_count += 1
    #                 error_messages.append(f"❌ <b>{exp.transaction_id} (A):</b> {str(e)}")
    #                 print(f"DEBUG CATEGORY A ERROR {exp.transaction_id}: {str(e)}")
    #
    #         # ==================================================
    #         # CATEGORY B – PAYMENT JE (Reimbursement based)
    #         # ==================================================
    #         if (
    #                 exp.report_status == 'Reimbursed'
    #                 and exp.reimbursement_date
    #                 and self.start_date.date() <= exp.reimbursement_date.date() <= self.end_date.date()
    #                 and not exp.is_category_b_posted
    #         ):
    #
    #             try:
    #                 company = exp.company_id
    #
    #                 working_config = self.env['expensify.working'].search([
    #                     ('company_id', '=', company.id)
    #                 ], limit=1)
    #                 if not working_config or not working_config.credit_bank_id:
    #                     if working_config and not working_config.credit_bank_id:
    #                         error_messages.append(
    #                             f"❌ <b>{exp.transaction_id}:</b> Bank account missing in config (Category B)")
    #                     continue
    #
    #                 ui_journal = working_config.journal_id
    #                 debit_account_id = working_config.credit_account_id.id
    #                 credit_account_id = working_config.credit_bank_id.id
    #
    #                 line_ids = [
    #                     (0, 0, {
    #                         'name': f"Expensify Payment: {exp.transaction_id}",
    #                         'account_id': debit_account_id,
    #                         'debit': exp.amount,
    #                         'credit': 0.0,
    #                         'company_id': company.id,
    #                     }),
    #                     (0, 0, {
    #                         'name': f"Bank Payment: {exp.transaction_id}",
    #                         'account_id': credit_account_id,
    #                         'debit': 0.0,
    #                         'credit': exp.amount,
    #                         'company_id': company.id,
    #                     })
    #                 ]
    #
    #                 move = self.env['account.move'].with_company(company).create({
    #                     'move_type': 'entry',
    #                     'journal_id': ui_journal.id,
    #                     'date': fields.Date.today(),
    #                     'ref': self.name,
    #                     'company_id': company.id,
    #                     'is_expensify_journal': True,
    #                     'line_ids': line_ids,
    #                 })
    #                 move.action_post()
    #
    #                 exp.is_category_b_posted = True
    #                 posted_count += 1
    #                 print(f"DEBUG CATEGORY B POSTED: {exp.transaction_id}")
    #
    #             except Exception as e:
    #                 failed_count += 1
    #                 error_messages.append(f"❌ <b>{exp.transaction_id} (B):</b> {str(e)}")
    #                 print(f"DEBUG CATEGORY B ERROR {exp.transaction_id}: {str(e)}")
    #
    #     # --- Chatter Summary Posting ---
    #     summary_msg = f"""
    #         <strong>Journal Posting Results:</strong><br/>
    #         <ul>
    #             <li>Total Expenses Processed: {total_to_process}</li>
    #             <li>Journal Entries Created: {posted_count}</li>
    #             <li>Failed Operations: {failed_count}</li>
    #         </ul>
    #     """
    #     if error_messages:
    #         summary_msg += "<strong>Failure Details:</strong><br/><ul>"
    #         for err in error_messages[:20]:  # Limit to 20 errors to avoid too long message
    #             summary_msg += f"<li>{err}</li>"
    #         summary_msg += "</ul>"
    #         if len(error_messages) > 20:
    #             summary_msg += "<i>...and more (see server logs)</i>"
    #
    #     self.message_post(body=summary_msg)
    #
    #     # ✅ Batch state update (UNCHANGED behavior)
    #     if posted_count:
    #         self.write({'state': 'posted'})
    #
    #     return {
    #         'type': 'ir.actions.client',
    #         'tag': 'display_notification',
    #         'params': {
    #             'title': _('Success') if failed_count == 0 else _('Completed with Errors'),
    #             'message': _(f'{posted_count} Journal Entries created. {failed_count} failed.'),
    #             'type': 'success' if failed_count == 0 else 'warning',
    #             'sticky': False,
    #             'next': {
    #                 'type': 'ir.actions.client',
    #                 'tag': 'reload',
    #             },
    #         }
    #     }
    def action_post_jurnol(self):
        """ Creates Journal Entries + Logs Failed Expenses in Batch """
        self.ensure_one()
        if not self.expense_ids:
            raise UserError(_("There are no expenses in this batch to post."))
        if self.state == 'posted':
            raise UserError(_("This batch has already been posted."))

        posted_count = 0
        failed_count = 0
        error_messages = []
        total_to_process = len(self.expense_ids)

        # Clear previous failed records
        self.failed_expense_ids.unlink()

        for exp in self.expense_ids:
            # Skip only if both categories are already posted
            if exp.is_category_a_posted and exp.is_category_b_posted:
                continue

            # ==================================================
            # CATEGORY A – EXPENSE JE (Approval based)
            # ==================================================
            if not exp.is_category_a_posted:
                fail_reason = None

                # Status Validation
                if exp.report_status not in ('Approved', 'Reimbursed'):
                    fail_reason = f"Status '{exp.report_status}' is not Approved/Reimbursed"

                # Date Validation
                elif not exp.approval_date or not (
                        self.start_date.date() <= exp.approval_date.date() <= self.end_date.date()):
                    d_val = exp.approval_date.date() if exp.approval_date else "N/A"
                    fail_reason = f"Approval Date ({d_val}) is outside Batch range"

                # Data Missing Validation
                elif not exp.gl_account_id:
                    fail_reason = "GL Account (Dropdown) missing"

                if fail_reason:
                    error_messages.append(f"⚠️ <b>{exp.transaction_id} (A):</b> {fail_reason}")
                    failed_count += 1

                    # Log Failed Expense
                    self.env['expensify.failed.expense'].create({
                        'batch_id': self.id,
                        'expense_id': exp.id,
                        'category': 'A',
                        'reason': fail_reason
                    })
                else:
                    # === Posting Category A JE ===
                    try:
                        company = exp.company_id
                        working_config = self.env['expensify.working'].search(
                            [('company_id', '=', company.id)], limit=1)
                        if not working_config:
                            fail_reason = f"No Config for {company.name}"
                            error_messages.append(f"❌ <b>{exp.transaction_id} (A):</b> {fail_reason}")
                            failed_count += 1
                            self.env['expensify.failed.expense'].create({
                                'batch_id': self.id,
                                'expense_id': exp.id,
                                'category': 'A',
                                'reason': fail_reason
                            })
                            continue

                        debit_account_id = exp.gl_account_id.id

                        # analytic_distribution = {}
                        # if exp.department:
                        #     dept_name = exp.department.strip()
                        #     analytic_account = self.env['account.analytic.account'].search(
                        #         [('name', '=', dept_name), ('company_id', '=', company.id)], limit=1)
                        #     if not analytic_account:
                        #         plan = self.env['account.analytic.plan'].search([], limit=1) or self.env[
                        #             'account.analytic.plan'].create({'name': 'Default Plan'})
                        #         analytic_account = self.env['account.analytic.account'].create(
                        #             {'name': dept_name, 'plan_id': plan.id, 'company_id': company.id})
                        #     analytic_distribution = {str(analytic_account.id): 100}

                        # --- NAYA CODE: Dropdown se direct ID uthayega ---
                        analytic_distribution = {}
                        if exp.department_id:
                            analytic_distribution = {str(exp.department_id.id): 100}

                        line_ids = [
                            (0, 0,
                             {'name': f"{exp.merchant}: {exp.description or 'Exp'}",
                              'account_id': debit_account_id,
                              'debit': exp.amount, 'credit': 0.0,
                              'analytic_distribution': analytic_distribution,
                              'company_id': company.id}),
                            (0, 0, {'name': f"Exp Ref: {exp.transaction_id}",
                                    'account_id': working_config.credit_account_id.id,
                                    'debit': 0.0,
                                    'credit': exp.amount,
                                    'company_id': company.id})
                        ]
                        move = self.env['account.move'].with_company(company).create({
                            'move_type': 'entry',
                            'journal_id': working_config.journal_id.id,
                            'date': fields.Date.today(),
                            'ref': self.name,
                            'company_id': company.id,
                            'is_expensify_journal': True,
                            'line_ids': line_ids,
                        })
                        move.action_post()
                        exp.is_category_a_posted = True
                        posted_count += 1
                    except Exception as e:
                        fail_reason = f"Error -> {str(e)}"
                        failed_count += 1
                        error_messages.append(f"❌ <b>{exp.transaction_id} (A):</b> {fail_reason}")
                        self.env['expensify.failed.expense'].create({
                            'batch_id': self.id,
                            'expense_id': exp.id,
                            'category': 'A',
                            'reason': fail_reason
                        })

            # ==================================================
            # CATEGORY B – PAYMENT JE (Reimbursement based)
            # ==================================================
            if exp.report_status == 'Reimbursed' and not exp.is_category_b_posted:
                fail_reason = None

                # Payment Date Validation
                if not exp.reimbursement_date or not (
                        self.start_date.date() <= exp.reimbursement_date.date() <= self.end_date.date()):
                    d_val = exp.reimbursement_date.date() if exp.reimbursement_date else "N/A"
                    fail_reason = f"Reimbursement Date ({d_val}) outside Batch range"

                if fail_reason:
                    error_messages.append(f"📅 <b>{exp.transaction_id} (B):</b> {fail_reason}")
                    failed_count += 1
                    self.env['expensify.failed.expense'].create({
                        'batch_id': self.id,
                        'expense_id': exp.id,
                        'category': 'B',
                        'reason': fail_reason
                    })
                else:
                    # === Posting Category B JE ===
                    try:
                        company = exp.company_id
                        working_config = self.env['expensify.working'].search(
                            [('company_id', '=', company.id)], limit=1)
                        if not working_config or not working_config.credit_bank_id:
                            fail_reason = "Bank Account not set in config"
                            error_messages.append(f"❌ <b>{exp.transaction_id} (B):</b> {fail_reason}")
                            failed_count += 1
                            self.env['expensify.failed.expense'].create({
                                'batch_id': self.id,
                                'expense_id': exp.id,
                                'category': 'B',
                                'reason': fail_reason
                            })
                            continue

                        line_ids = [
                            (0, 0, {'name': f"Exp Payment: {exp.transaction_id}",
                                    'account_id': working_config.credit_account_id.id,
                                    'debit': exp.amount,
                                    'credit': 0.0,
                                    'company_id': company.id}),
                            (0, 0, {'name': f"Bank Payment: {exp.transaction_id}",
                                    'account_id': working_config.credit_bank_id.id,
                                    'debit': 0.0,
                                    'credit': exp.amount,
                                    'company_id': company.id})
                        ]
                        move = self.env['account.move'].with_company(company).create({
                            'move_type': 'entry',
                            'journal_id': working_config.journal_id.id,
                            'date': fields.Date.today(),
                            'ref': self.name,
                            'company_id': company.id,
                            'is_expensify_journal': True,
                            'line_ids': line_ids,
                        })
                        move.action_post()
                        exp.is_category_b_posted = True
                        posted_count += 1
                    except Exception as e:
                        fail_reason = f"Error -> {str(e)}"
                        failed_count += 1
                        error_messages.append(f"❌ <b>{exp.transaction_id} (B):</b> {fail_reason}")
                        self.env['expensify.failed.expense'].create({
                            'batch_id': self.id,
                            'expense_id': exp.id,
                            'category': 'B',
                            'reason': fail_reason
                        })

        if posted_count > 0:
            self.write({'state': 'posted'})

        return {
            'type': 'ir.actions.client',
            'tag': 'display_notification',
            'params': {
                'title': _('Posting Completed'),
                'message': _(f'{posted_count} entries created, {failed_count} skipped/failed.'),
                'type': 'success' if failed_count == 0 else 'warning',
                'next': {'type': 'ir.actions.client', 'tag': 'reload'},
            }
        }

    # def action_post_jurnol(self):
    #     """ Creates Journal Entries + Detailed Reasons for Skipping/Failure """
    #     self.ensure_one()
    #     if not self.expense_ids:
    #         raise UserError(_("There are no expenses in this batch to post."))
    #     if self.state == 'posted':
    #         raise UserError(_("This batch has already been posted."))
    #
    #     posted_count = 0
    #     failed_count = 0
    #     error_messages = []
    #     total_to_process = len(self.expense_ids)
    #
    #     for exp in self.expense_ids:
    #         # Skip only if both categories are already posted
    #         if exp.is_category_a_posted and exp.is_category_b_posted:
    #             continue
    #
    #         # ==================================================
    #         # CATEGORY A – EXPENSE JE (Approval based)
    #         # ==================================================
    #         if not exp.is_category_a_posted:
    #             # Reason 1: Status Validation
    #             if exp.report_status not in ('Approved', 'Reimbursed'):
    #                 error_messages.append(
    #                     f"⚠️ <b>{exp.transaction_id} (A):</b> Status '{exp.report_status}' is not Approved/Reimbursed")
    #                 failed_count += 1
    #             # Reason 2: Date Validation
    #             elif not exp.approval_date or not (
    #                     self.start_date.date() <= exp.approval_date.date() <= self.end_date.date()):
    #                 d_val = exp.approval_date.date() if exp.approval_date else "N/A"
    #                 error_messages.append(
    #                     f"📅 <b>{exp.transaction_id} (A):</b> Approval Date ({d_val}) is outside Batch range")
    #                 failed_count += 1
    #             # Reason 3: Data Missing Validation
    #             elif not exp.gl_category:
    #                 error_messages.append(f"❌ <b>{exp.transaction_id} (A):</b> GL Category (Code) missing")
    #                 failed_count += 1
    #             else:
    #                 # AGAR SAB SAHI HAI, TOH ORIGINAL ACCOUNTING LOGIC:
    #                 try:
    #                     company = exp.company_id
    #                     working_config = self.env['expensify.working'].search([('company_id', '=', company.id)],
    #                                                                           limit=1)
    #                     if not working_config:
    #                         error_messages.append(f"❌ <b>{exp.transaction_id} (A):</b> No Config for {company.name}")
    #                         failed_count += 1
    #                         continue
    #
    #                     debit_account_id = self._get_account_from_gl_code(exp.gl_category, company)
    #
    #                     analytic_distribution = {}
    #                     if exp.department:
    #                         dept_name = exp.department.strip()
    #                         analytic_account = self.env['account.analytic.account'].search(
    #                             [('name', '=', dept_name), ('company_id', '=', company.id)], limit=1)
    #                         if not analytic_account:
    #                             plan = self.env['account.analytic.plan'].search([], limit=1) or self.env[
    #                                 'account.analytic.plan'].create({'name': 'Default Plan'})
    #                             analytic_account = self.env['account.analytic.account'].create(
    #                                 {'name': dept_name, 'plan_id': plan.id, 'company_id': company.id})
    #                         analytic_distribution = {str(analytic_account.id): 100}
    #
    #                     line_ids = [
    #                         (0, 0,
    #                          {'name': f"{exp.merchant}: {exp.description or 'Exp'}", 'account_id': debit_account_id,
    #                           'debit': exp.amount, 'credit': 0.0, 'analytic_distribution': analytic_distribution,
    #                           'company_id': company.id}),
    #                         (0, 0, {'name': f"Exp Ref: {exp.transaction_id}",
    #                                 'account_id': working_config.credit_account_id.id, 'debit': 0.0,
    #                                 'credit': exp.amount, 'company_id': company.id})
    #                     ]
    #                     move = self.env['account.move'].with_company(company).create({
    #                         'move_type': 'entry', 'journal_id': working_config.journal_id.id,
    #                         'date': fields.Date.today(), 'ref': self.name, 'company_id': company.id,
    #                         'is_expensify_journal': True, 'line_ids': line_ids,
    #                     })
    #                     move.action_post()
    #                     exp.is_category_a_posted = True
    #                     posted_count += 1
    #                 except Exception as e:
    #                     failed_count += 1
    #                     error_messages.append(f"❌ <b>{exp.transaction_id} (A):</b> Error -> {str(e)}")
    #
    #         # ==================================================
    #         # CATEGORY B – PAYMENT JE (Reimbursement based)
    #         # ==================================================
    #         if exp.report_status == 'Reimbursed' and not exp.is_category_b_posted:
    #             # Reason 4: Payment Date Validation
    #             if not exp.reimbursement_date or not (
    #                     self.start_date.date() <= exp.reimbursement_date.date() <= self.end_date.date()):
    #                 d_val = exp.reimbursement_date.date() if exp.reimbursement_date else "N/A"
    #                 error_messages.append(
    #                     f"📅 <b>{exp.transaction_id} (B):</b> Reimbursement Date ({d_val}) outside Batch range")
    #                 failed_count += 1
    #             else:
    #                 # AGAR SAB SAHI HAI, TOH ORIGINAL ACCOUNTING LOGIC:
    #                 try:
    #                     company = exp.company_id
    #                     working_config = self.env['expensify.working'].search([('company_id', '=', company.id)],
    #                                                                           limit=1)
    #                     if not working_config or not working_config.credit_bank_id:
    #                         error_messages.append(f"❌ <b>{exp.transaction_id} (B):</b> Bank Account not set in config")
    #                         failed_count += 1
    #                         continue
    #
    #                     line_ids = [
    #                         (0, 0, {'name': f"Exp Payment: {exp.transaction_id}",
    #                                 'account_id': working_config.credit_account_id.id, 'debit': exp.amount,
    #                                 'credit': 0.0, 'company_id': company.id}),
    #                         (0, 0, {'name': f"Bank Payment: {exp.transaction_id}",
    #                                 'account_id': working_config.credit_bank_id.id, 'debit': 0.0, 'credit': exp.amount,
    #                                 'company_id': company.id})
    #                     ]
    #                     move = self.env['account.move'].with_company(company).create({
    #                         'move_type': 'entry', 'journal_id': working_config.journal_id.id,
    #                         'date': fields.Date.today(), 'ref': self.name, 'company_id': company.id,
    #                         'is_expensify_journal': True, 'line_ids': line_ids,
    #                     })
    #                     move.action_post()
    #                     exp.is_category_b_posted = True
    #                     posted_count += 1
    #                 except Exception as e:
    #                     failed_count += 1
    #                     error_messages.append(f"❌ <b>{exp.transaction_id} (B):</b> Error -> {str(e)}")
    #
    #     # --- Chatter Post Summary ---
    #     summary_msg = f"""
    #         <strong>Posting Execution Summary:</strong><br/>
    #         <ul>
    #             <li>Total Expenses in Batch: {total_to_process}</li>
    #             <li>Created Journal Entries: {posted_count}</li>
    #             <li>Skipped/Failed Operations: {failed_count}</li>
    #         </ul>
    #     """
    #     if error_messages:
    #         summary_msg += "<strong>Details for Skipped/Failed:</strong><ul>"
    #         for err in error_messages[:40]:
    #             summary_msg += f"<li>{err}</li>"
    #         summary_msg += "</ul>"
    #
    #     self.message_post(body=summary_msg)
    #
    #     if posted_count > 0:
    #         self.write({'state': 'posted'})
    #
    #     return {
    #         'type': 'ir.actions.client',
    #         'tag': 'display_notification',
    #         'params': {
    #             'title': _('Posting Completed'),
    #             'message': _(f'{posted_count} entries created, {failed_count} skipped/failed.'),
    #             'type': 'success' if failed_count == 0 else 'warning',
    #             'next': {'type': 'ir.actions.client', 'tag': 'reload'},
    #         }
    #     }
    #
    def _get_account_from_gl_code(self, gl_code, company):
        """
        Matches GL Code string to account.account code.
        Odoo 18 uses 'company_ids' (Many2many) for accounts.
        """
        clean_code = str(gl_code).strip()
        Account = self.env['account.account'].with_company(company)

        # Search by code and ensure it is active for the target company
        account = Account.search([
            ('code', '=', clean_code),
            ('company_ids', 'in', [company.id])
        ], limit=1)

        if not account:
            raise UserError(_("Account code '%s' not found in CoA for company %s.") % (gl_code, company.name))

        return account.id



# -------------------------------------------------------------------------
# Expensify Working Model
# -------------------------------------------------------------------------
class ExpensifyWorking(models.Model):
    _name = 'expensify.working'
    _description = 'Expensify Integration'

    name = fields.Char(default="Expensify Sync")
    partner_user_id = fields.Char(required=True)
    partner_user_secret = fields.Char(required=True)

    # journal_id = fields.Many2one('account.journal', required=True)

    journal_id = fields.Many2one(
        'account.journal',
        string='Journal',
        domain="[('company_id', '=', company_id)]"
    )
    debit_account_id = fields.Many2one('account.account')
    credit_account_id = fields.Many2one('account.account', required=True)

    company_id = fields.Many2one(
        'res.company',
        compute='_compute_company_id',
        store=False,
        readonly=True
    )



    policy_id = fields.Many2many(
        'expensify.workspaces',
        string="Workspace Policies",
        domain="[('company_id', '=', company_id)]"
    )



    credit_bank_id = fields.Many2one('account.account', required=True)







    expense_line_ids = fields.One2many(
        'expensify.expense',
        'working_id',
        string='Expenses'
    )



    move_id = fields.Many2one('account.move', readonly=True)
    raw_csv_data = fields.Text(readonly=True)
    last_response_preview = fields.Html(readonly=True)

    sync_start_date = fields.Datetime(required=True)
    sync_end_date = fields.Datetime(required=True)
    last_approved_date = fields.Datetime()
    has_more_data = fields.Boolean(default=True)
    sync_offset = fields.Integer(default=0)
    sync_completed = fields.Boolean(default=False)

    @api.depends_context('allowed_company_ids')
    def _compute_company_id(self):
        for rec in self:
            # 1. Update the company to the current active company
            company = self.env.company
            rec.company_id = company

            print(f"--- COMPUTE START for Record {rec.id} ---")

            # 2. Check: Is the existing policy linked to the current company?
            # We check if any of the currently selected policies belong to a different company
            wrong_company_policies = rec.policy_id.filtered(lambda p: p.company_id != company)

            # 3. Logic: Update if empty OR if the policies belong to the wrong company
            if not rec.policy_id or wrong_company_policies:
                print(f"Policy is either empty or belongs to a different company. Resetting...")

                policies = self.env['expensify.workspaces'].search([
                    ('company_id', '=', company.id)
                ], limit=1)

                if policies:
                    rec.policy_id = [(6, 0, policies.ids)]
                    print(f"Successfully assigned policy {policies.ids} for company {company.name}")
                else:
                    # If the new company has NO policies, clear the field
                    rec.policy_id = [(5, 0, 0)]
                    print("No policies found for this company. Cleared field.")
            else:
                print(f"Policy {rec.policy_id.ids} is already correct for company {company.name}. No change needed.")

    @api.model
    def create(self, vals):
        print(f"--- CREATE START ---")
        print(f"Incoming Vals: {vals}")

        if not vals.get('company_id'):
            vals['company_id'] = self.env.company.id
            print(f"Defaulting company_id in vals to: {vals['company_id']}")

        rec = super().create(vals)

        policies = self.env['expensify.workspaces'].search([
            ('company_id', '=', rec.company_id.id)
        ])

        # DEBUG: Check search results during creation
        print(f"Create Search found {len(policies)} policies.")

        if policies:
            # Limit to 1 here as well
            rec.policy_id = [(6, 0, [policies[0].id])]
            print(f"Final policy assigned to record {rec.id}: {rec.policy_id}")

        return rec


    # #
    # @api.depends_context('allowed_company_ids')
    # def _compute_company_id(self):
    #     for rec in self:
    #         company = self.env.company
    #         rec.company_id = company
    #         print(f"Assigning company_id: {company.id} ({company.name}) to record {rec.id}")
    #
    #         # 🔥 AUTO LOAD POLICIES OF THAT COMPANY
    #         policies = self.env['expensify.workspaces'].search([
    #             ('company_id', '=', company.id)
    #         ])
    #         rec.policy_id = [(6, 0, policies.ids)]
    #         print(f"Found policies for company {company.id}: {policies.ids}")
    #
    # @api.model
    # def create(self, vals):
    #     if not vals.get('company_id'):
    #         vals['company_id'] = self.env.company.id
    #
    #     rec = super().create(vals)
    #
    #     policies = self.env['expensify.workspaces'].search([
    #         ('company_id', '=', rec.company_id.id)
    #     ],limit=1)
    #
    #     rec.policy_id = [(6, 0, policies.ids)]
    #     return rec

    # ---------------------------------------------------------------------
    # Helpers
    # ---------------------------------------------------------------------
    def _get_debit_account_from_gl_category(self, gl_category):
        gl_category = (gl_category or "").strip()
        if not gl_category:
            return False

        return self.env['account.account'].search([
            ('name', 'ilike', gl_category),
            ('company_ids', 'in', [self.company_id.id]),
        ], limit=1)

    def _csv_to_html_table(self, csv_data, max_rows=50):
        reader = list(csv.DictReader(io.StringIO(csv_data)))
        if not reader:
            return ""
        reader = reader[:max_rows]
        headers = reader[0].keys()

        html = "<table border='1' style='border-collapse:collapse;width:100%'>"
        html += "<thead><tr>" + "".join(f"<th>{h}</th>" for h in headers) + "</tr></thead><tbody>"
        for row in reader:
            html += "<tr>" + "".join(f"<td>{row[h]}</td>" for h in headers) + "</tr>"
        html += "</tbody></table>"
        return html

    def _safe_datetime(self, value):
        """Convert CSV value to a valid datetime object or None, strip milliseconds"""
        if not value:
            return None
        try:
            # Remove fractional seconds if present
            if '.' in value:
                value = value.split('.')[0]
            return datetime.strptime(value, "%Y-%m-%d %H:%M:%S")
        except Exception:
            return None

    def action_fetch_expensify(self):
        self.ensure_one()

        if not self.policy_id:
            raise UserError(_("Please select at least one Policy before fetching data."))

        url = 'https://integrations.expensify.com/Integration-Server/ExpensifyIntegrations'
        headers = {"Content-Type": "application/x-www-form-urlencoded; charset=UTF-8"}

        # 1. API Level Filtering - Multiple Policies ki list nikalna
        policy_list = self.policy_id.mapped('policy')  # Saari policy strings ki list

        filters = {
            "status": "APPROVED",
            "startDate": self.sync_start_date.strftime("%Y-%m-%d"),
            "endDate": self.sync_end_date.strftime("%Y-%m-%d"),
            "dateFilter": "expenseDate",
            "policyIDList": policy_list,  # Puri list Expensify ko jayegi
        }

        # Create batch record
        batch = self.env['expensify.batch'].create({
            'name': f"{self.sync_start_date.date()} - {self.sync_end_date.date()}",
            'start_date': self.sync_start_date,
            'end_date': self.sync_end_date,
            'state': 'draft',
        })

        request_job_description = {
            "type": "file",
            "credentials": {
                "partnerUserID": self.partner_user_id,
                "partnerUserSecret": self.partner_user_secret,
            },
            "onReceive": {"immediateResponse": ["returnRandomFileName"]},
            "inputSettings": {"type": "combinedReportData", "filters": filters},
            "outputSettings": {"fileExtension": "csv"}
        }

        # Request the file
        response = requests.post(
            url, headers=headers,
            data={"requestJobDescription": json.dumps(request_job_description), "template": EXPENSIFY_TEMPLATE},
            timeout=60
        )

        file_name = response.text.strip()
        if not file_name.endswith(".csv"):
            raise UserError(_("Invalid Expensify response: %s") % file_name)

        # Download the file
        download_response = requests.post(
            url, headers=headers,
            data={"requestJobDescription": json.dumps({
                "type": "download",
                "credentials": {"partnerUserID": self.partner_user_id, "partnerUserSecret": self.partner_user_secret},
                "fileName": file_name, "fileSystem": "integrationServer",
            })},
            timeout=60
        )
        download_response.raise_for_status()

        csv_text = download_response.text or ""
        if not csv_text.strip():
            self.has_more_data = False
            return True

        # 2. Raw Data Preview update
        self.raw_csv_data = self.raw_csv_data + "\n" + "\n".join(
            csv_text.splitlines()[1:]) if self.raw_csv_data else csv_text

        reader = list(csv.DictReader(io.StringIO(csv_text)))
        Expense = self.env['expensify.expense']

        # 3. Process and Filter Rows for Multiple Policies
        for row in reader:
            txn_id = row.get('Transaction ID')
            report_status = (row.get('Report Status') or '').strip()

            # 1. Amount parse karein (Cents to Dollars/Rupees)
            try:
                amount = float(row.get('Amount') or 0.0) / 100.0
            except ValueError:
                amount = 0.0

            # 2. Manager ki Requirement: Status check + Zero balance check
            if report_status not in ('Approved', 'Reimbursed') or amount <= 0:
                _logger.info("Skipping Txn %s: Status=%s, Amount=%s", txn_id, report_status, amount)
                continue

            # 3. Policy aur Transaction ID basic checks
            if not txn_id:
                continue

            row_policy_id = str(row.get('Policy ID') or '').strip()

            # ... yahan se aapka purana matching_policy_rec wala code shuru hoga

            # Check: Kya CSV ki ye row hamari selected policies mein se kisi ek ki hai?
            matching_policy_rec = self.policy_id.filtered(lambda p: p.policy and p.policy.strip() == row_policy_id)

            if not matching_policy_rec:
                continue  # Agar selected policy nahi hai, toh ignore karein

            # Duplicate Check: Txn ID + Company + Policy ID string
            existing_expense = Expense.search([
                ('transaction_id', '=', txn_id),
                ('company_id', '=', self.company_id.id),
                ('policy_id', '=', row_policy_id),
            ], limit=1)

            if existing_expense:
                continue


            # --- YAHAN SE ADD KAREIN (Logic for GL Dropdown) ---
            gl_string = (row.get('GL Code') or '').strip()

            # Odoo mein account search karein (Code ke basis par)
            matched_account = self.env['account.account'].search([
                ('code', '=', gl_string),
                ('company_ids', 'in', [self.company_id.id])
            ], limit=1)

            # action_fetch_expensify function ke andar loop mein:

            dept_name = (row.get('Department') or '').strip()

            # Odoo mein Analytic Account search karein
            matched_dept = self.env['account.analytic.account'].search([
                ('name', '=', dept_name),
                ('company_id', '=', self.company_id.id)
            ], limit=1)

            # 4. Create the Record
            Expense.create({
                'working_id': self.id,
                'batch_id': batch.id,
                'company_id': self.company_id.id,
                'transaction_id': txn_id,
                'report_id': row.get('Report ID'),
                'policy_id': row_policy_id,
                'workspace_id': matching_policy_rec[0].id,  # Matching Odoo record ID
                'merchant': row.get('Merchant'),
                'description': row.get('Description'),
                'gl_account_id': matched_account.id if matched_account else False,
                'department_id': matched_dept.id if matched_dept else False,
                'amount': amount,
                'approval_date': self._safe_datetime(row.get('Approval Date')),
                'reimbursement_date': self._safe_datetime(row.get('Reimbursement Date')),
                'workspace': row.get('Workspace'),
                'report_status': row.get('Report Status'),
                'state': 'draft',
            })

        self.last_response_preview = self._csv_to_html_table(self.raw_csv_data)
        self.has_more_data = len(reader) >= 1000

        return {
            'name': _('Expensify Batch'),
            'type': 'ir.actions.act_window',
            'res_model': 'expensify.batch',
            'view_mode': 'form',
            'res_id': batch.id,
            'target': 'current',
        }



    # ---------------------------------------------------------------------
    # Single expense journal entry (used by batch post)
    # ---------------------------------------------------------------------
    def action_create_journal_entry_for_expense(self, exp):
        Move = self.env['account.move']
        try:
            txn_date = fields.Date.from_string(exp.approval_date[:10])
        except Exception:
            return False

        debit_account = self._get_debit_account_from_gl_category(exp.gl_category)
        if not debit_account:
            return False

        ref = f"Expensify [{exp.report_id} | {exp.transaction_id}]"
        if Move.search([('ref', '=', ref), ('company_id', '=', self.company_id.id)], limit=1):
            exp.state = 'posted'
            return False

        move = Move.create({
            'company_id': self.company_id.id,
            'journal_id': self.journal_id.id,
            'date': txn_date,
            'ref': ref,
            'line_ids': [
                (0, 0, {'name': exp.merchant, 'account_id': debit_account.id, 'debit': exp.amount}),
                (0, 0, {'name': exp.merchant, 'account_id': self.credit_account_id.id, 'credit': exp.amount}),
            ]
        })
        move.action_post()
        exp.journal_entry_id = move.id
        exp.state = 'posted'
        return True

    # ---------------------------------------------------------------------
    # Bulk journal entry creation (existing method)
    # ---------------------------------------------------------------------
    def action_create_journal_entry(self):
        self.ensure_one()
        Expense = self.env['expensify.expense']
        expenses = Expense.search([
            ('state', '=', 'draft'),
            ('company_id', '=', self.company_id.id),
            ('working_id', '=', self.id)
        ], limit=1000)
        for exp in expenses:
            self.action_create_journal_entry_for_expense(exp)
        return True

    # ---------------------------------------------------------------------
    # Download Excel
    # ---------------------------------------------------------------------
    def action_download_excel(self):
        self.ensure_one()
        if not self.raw_csv_data:
            raise UserError(_("No data available to download."))

        output = io.BytesIO()
        import xlsxwriter
        workbook = xlsxwriter.Workbook(output, {'in_memory': True})
        sheet = workbook.add_worksheet('Expensify')

        reader = csv.reader(io.StringIO(self.raw_csv_data))
        for r, row in enumerate(reader):
            for c, col in enumerate(row):
                sheet.write(r, c, col)

        workbook.close()
        output.seek(0)

        attachment = self.env['ir.attachment'].create({
            'name': 'expensify_data.xlsx',
            'type': 'binary',
            'datas': base64.b64encode(output.read()),
            'res_model': self._name,
            'res_id': self.id,
        })

        return {
            'type': 'ir.actions.act_url',
            'url': f'/web/content/{attachment.id}?download=true',
            'target': 'self',
        }
