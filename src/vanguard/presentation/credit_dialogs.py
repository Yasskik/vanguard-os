"""Credit input dialogs — dossier, facility, adjustments, covenants, refinance, rate path."""

from __future__ import annotations

from decimal import Decimal

from PySide6 import QtWidgets
from PySide6.QtCore import Qt

from vanguard.application.credit import validate_decimal_text
from vanguard.infrastructure.repositories import credit_repo


class DossierFacilityDialog(QtWidgets.QDialog):
    """Create or edit borrower dossier + loan terms with source/rationale."""

    def __init__(
        self,
        parent: QtWidgets.QWidget | None = None,
        *,
        dossier: credit_repo.DossierRecord | None = None,
        facility: credit_repo.FacilityRecord | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle("Edit credit dossier & loan terms")
        self.setMinimumWidth(520)
        self._err = QtWidgets.QLabel("")
        self._err.setObjectName("kvKey")
        self._err.setStyleSheet("color: #B94B50;")
        self._err.setWordWrap(True)

        form = QtWidgets.QFormLayout(self)
        form.setFieldGrowthPolicy(QtWidgets.QFormLayout.FieldGrowthPolicy.ExpandingFieldsGrow)

        self.lending_label = QtWidgets.QComboBox()
        self.lending_label.addItems(["Hypothetical", "Actual"])
        if dossier:
            idx = self.lending_label.findText(dossier.lending_label)
            if idx >= 0:
                self.lending_label.setCurrentIndex(idx)
        form.addRow("Lending label *", self.lending_label)

        self.purpose = QtWidgets.QLineEdit(dossier.purpose if dossier else "")
        self.currency = QtWidgets.QLineEdit(dossier.currency if dossier else "XTS")
        self.profile = QtWidgets.QPlainTextEdit(dossier.borrower_profile if dossier else "")
        self.profile.setMaximumHeight(70)
        self.collateral = QtWidgets.QLineEdit(dossier.collateral_notes if dossier else "")
        self.seniority = QtWidgets.QLineEdit(dossier.seniority if dossier else "")
        form.addRow("Purpose", self.purpose)
        form.addRow("Currency", self.currency)
        form.addRow("Borrower profile", self.profile)
        form.addRow("Collateral notes", self.collateral)
        form.addRow("Seniority", self.seniority)

        form.addRow(QtWidgets.QLabel("— Loan terms —"))
        self.fac_name = QtWidgets.QLineEdit(facility.name if facility else "Facility")
        self.principal = QtWidgets.QLineEdit(
            facility.principal_text if facility and facility.principal_text else ""
        )
        self.draw_date = QtWidgets.QLineEdit(facility.draw_date if facility else "2026-01-01")
        self.instalments = QtWidgets.QLineEdit(
            str(facility.instalments) if facility and facility.instalments is not None else ""
        )
        self.frequency = QtWidgets.QComboBox()
        self.frequency.addItems(["annual", "semi-annual", "quarterly", "monthly"])
        if facility:
            fi = self.frequency.findText(facility.frequency)
            if fi >= 0:
                self.frequency.setCurrentIndex(fi)
        self.rate_type = QtWidgets.QComboBox()
        self.rate_type.addItems(["fixed", "variable"])
        if facility:
            ri = self.rate_type.findText(facility.rate_type)
            if ri >= 0:
                self.rate_type.setCurrentIndex(ri)
        self.annual_rate = QtWidgets.QLineEdit(
            facility.annual_rate_text if facility and facility.annual_rate_text else ""
        )
        self.amort = QtWidgets.QComboBox()
        self.amort.addItems(
            ["equal_principal", "annuity", "interest_only", "balloon_amortizing", "custom"]
        )
        if facility:
            ai = self.amort.findText(facility.amortization_type)
            if ai >= 0:
                self.amort.setCurrentIndex(ai)
        self.balloon = QtWidgets.QLineEdit(
            facility.balloon_text if facility and facility.balloon_text else ""
        )
        self.grace = QtWidgets.QLineEdit(str(facility.grace_periods) if facility else "0")
        self.fac_currency = QtWidgets.QLineEdit(
            facility.currency if facility else (dossier.currency if dossier else "XTS")
        )
        self.source = QtWidgets.QPlainTextEdit(facility.source_or_rationale if facility else "")
        self.source.setMaximumHeight(60)
        self.periodic_fee = QtWidgets.QLineEdit("")
        self.upfront_fee = QtWidgets.QLineEdit("")

        form.addRow("Facility name", self.fac_name)
        form.addRow("Principal", self.principal)
        form.addRow("Facility currency", self.fac_currency)
        form.addRow("Draw date (YYYY-MM-DD)", self.draw_date)
        form.addRow("Instalments", self.instalments)
        form.addRow("Frequency", self.frequency)
        form.addRow("Rate type", self.rate_type)
        form.addRow("Annual rate (e.g. 0.10)", self.annual_rate)
        form.addRow("Amortization", self.amort)
        form.addRow("Balloon", self.balloon)
        form.addRow("Grace periods", self.grace)
        form.addRow("Periodic fee", self.periodic_fee)
        form.addRow("Upfront fee", self.upfront_fee)
        form.addRow("Source / rationale *", self.source)
        form.addRow(self._err)

        btns = QtWidgets.QDialogButtonBox(
            QtWidgets.QDialogButtonBox.StandardButton.Ok
            | QtWidgets.QDialogButtonBox.StandardButton.Cancel
        )
        btns.accepted.connect(self._accept)
        btns.rejected.connect(self.reject)
        form.addRow(btns)

    def _accept(self) -> None:
        try:
            validate_decimal_text(self.principal.text(), field="Principal", allow_empty=True)
            validate_decimal_text(self.annual_rate.text(), field="Annual rate", allow_empty=True)
            validate_decimal_text(self.balloon.text(), field="Balloon", allow_empty=True)
            validate_decimal_text(self.periodic_fee.text(), field="Periodic fee", allow_empty=True)
            validate_decimal_text(self.upfront_fee.text(), field="Upfront fee", allow_empty=True)
            inst = self.instalments.text().strip()
            if inst:
                n = int(inst)
                if n <= 0:
                    raise ValueError("Instalments must be a positive whole number")
            grace = self.grace.text().strip() or "0"
            g = int(grace)
            if g < 0:
                raise ValueError("Grace periods cannot be negative")
            if not self.source.toPlainText().strip():
                raise ValueError("Source / rationale is required for loan terms")
        except ValueError as exc:
            self._err.setText(str(exc))
            return
        except Exception as exc:  # noqa: BLE001
            self._err.setText(f"Invalid input: {exc}")
            return
        self.accept()

    def dossier_payload(self) -> dict[str, str]:
        return {
            "lending_label": self.lending_label.currentText(),
            "purpose": self.purpose.text().strip(),
            "currency": self.currency.text().strip(),
            "borrower_profile": self.profile.toPlainText().strip(),
            "collateral_notes": self.collateral.text().strip(),
            "seniority": self.seniority.text().strip(),
        }

    def facility_payload(self) -> dict[str, object]:
        inst = self.instalments.text().strip()
        return {
            "name": self.fac_name.text().strip() or "Facility",
            "principal_text": self.principal.text().strip() or None,
            "currency": self.fac_currency.text().strip(),
            "draw_date": self.draw_date.text().strip(),
            "instalments": int(inst) if inst else None,
            "frequency": self.frequency.currentText(),
            "rate_type": self.rate_type.currentText(),
            "annual_rate_text": self.annual_rate.text().strip() or None,
            "rate_basis": "nominal_div_m",
            "amortization_type": self.amort.currentText(),
            "balloon_text": self.balloon.text().strip() or None,
            "grace_periods": int(self.grace.text().strip() or "0"),
            "rounding_mode": "none",
            "source_or_rationale": self.source.toPlainText().strip(),
            "periodic_fee_text": self.periodic_fee.text().strip() or None,
            "upfront_fee_text": self.upfront_fee.text().strip() or None,
        }


class AdjustmentDialog(QtWidgets.QDialog):
    def __init__(self, parent: QtWidgets.QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Add CFADS adjustment")
        form = QtWidgets.QFormLayout(self)
        self.period = QtWidgets.QLineEdit("2026")
        self.amount = QtWidgets.QLineEdit()
        self.description = QtWidgets.QLineEdit()
        self.source = QtWidgets.QLineEdit()
        self.rationale = QtWidgets.QLineEdit()
        self.recurrence = QtWidgets.QComboBox()
        self.recurrence.addItems(["one-off", "recurring"])
        self._err = QtWidgets.QLabel("")
        self._err.setStyleSheet("color: #B94B50;")
        form.addRow("Period label", self.period)
        form.addRow("Amount", self.amount)
        form.addRow("Description", self.description)
        form.addRow("Source *", self.source)
        form.addRow("Rationale *", self.rationale)
        form.addRow("Recurrence", self.recurrence)
        form.addRow(self._err)
        btns = QtWidgets.QDialogButtonBox(
            QtWidgets.QDialogButtonBox.StandardButton.Ok
            | QtWidgets.QDialogButtonBox.StandardButton.Cancel
        )
        btns.accepted.connect(self._accept)
        btns.rejected.connect(self.reject)
        form.addRow(btns)

    def _accept(self) -> None:
        try:
            validate_decimal_text(self.amount.text(), field="Amount", allow_empty=False)
            if not self.source.text().strip():
                raise ValueError("Source is required")
            if not self.rationale.text().strip():
                raise ValueError("Rationale is required")
        except ValueError as exc:
            self._err.setText(str(exc))
            return
        self.accept()

    def payload(self) -> dict[str, str]:
        return {
            "period_label": self.period.text().strip(),
            "amount_text": self.amount.text().strip(),
            "description": self.description.text().strip(),
            "source": self.source.text().strip(),
            "rationale": self.rationale.text().strip(),
            "recurrence": self.recurrence.currentText(),
        }


class CovenantDialog(QtWidgets.QDialog):
    def __init__(self, parent: QtWidgets.QWidget | None = None) -> None:
        super().__init__(parent)
        self.setWindowTitle("Add covenant threshold")
        form = QtWidgets.QFormLayout(self)
        self.name = QtWidgets.QLineEdit("Minimum DSCR")
        self.metric_edit = QtWidgets.QLineEdit("DSCR")
        self.operator = QtWidgets.QComboBox()
        self.operator.addItems([">=", "<=", ">", "<", "="])
        self.threshold = QtWidgets.QLineEdit()
        self.source = QtWidgets.QLineEdit()
        self.source_date = QtWidgets.QLineEdit("2026-01-01")
        self._err = QtWidgets.QLabel("")
        self._err.setStyleSheet("color: #B94B50;")
        form.addRow("Name", self.name)
        form.addRow("Metric", self.metric_edit)
        form.addRow("Operator", self.operator)
        form.addRow("Threshold", self.threshold)
        form.addRow("Source *", self.source)
        form.addRow("Source date", self.source_date)
        form.addRow(self._err)
        btns = QtWidgets.QDialogButtonBox(
            QtWidgets.QDialogButtonBox.StandardButton.Ok
            | QtWidgets.QDialogButtonBox.StandardButton.Cancel
        )
        btns.accepted.connect(self._accept)
        btns.rejected.connect(self.reject)
        form.addRow(btns)

    def _accept(self) -> None:
        try:
            validate_decimal_text(self.threshold.text(), field="Threshold", allow_empty=False)
            if not self.source.text().strip():
                raise ValueError(
                    "Source is required — covenants only with entered sourced thresholds"
                )
            if not self.name.text().strip():
                raise ValueError("Name is required")
        except ValueError as exc:
            self._err.setText(str(exc))
            return
        self.accept()

    def payload(self) -> dict[str, str]:
        return {
            "name": self.name.text().strip(),
            "metric": self.metric_edit.text().strip() or "DSCR",
            "operator": self.operator.currentText(),
            "threshold_text": self.threshold.text().strip(),
            "source": self.source.text().strip(),
            "source_date": self.source_date.text().strip(),
        }


class RefinanceDialog(QtWidgets.QDialog):
    def __init__(
        self,
        parent: QtWidgets.QWidget | None = None,
        *,
        old_facility_id: str = "",
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle("Enter refinance scenario")
        self._old_facility_id = old_facility_id
        form = QtWidgets.QFormLayout(self)
        self.date = QtWidgets.QLineEdit("2028-01-01")
        self.repaid = QtWidgets.QLineEdit()
        self.fee = QtWidgets.QLineEdit()
        self.rationale = QtWidgets.QPlainTextEdit()
        self.rationale.setMaximumHeight(70)
        self._err = QtWidgets.QLabel("")
        self._err.setStyleSheet("color: #B94B50;")
        note = QtWidgets.QLabel(
            "Refinance is never assumed. Enter date, repaid amount and rationale to model one."
        )
        note.setWordWrap(True)
        note.setObjectName("kvKey")
        form.addRow(note)
        form.addRow("Refinance date", self.date)
        form.addRow("Repaid amount", self.repaid)
        form.addRow("Fee", self.fee)
        form.addRow("Rationale *", self.rationale)
        form.addRow(self._err)
        btns = QtWidgets.QDialogButtonBox(
            QtWidgets.QDialogButtonBox.StandardButton.Ok
            | QtWidgets.QDialogButtonBox.StandardButton.Cancel
        )
        btns.accepted.connect(self._accept)
        btns.rejected.connect(self.reject)
        form.addRow(btns)

    def _accept(self) -> None:
        try:
            validate_decimal_text(self.repaid.text(), field="Repaid amount", allow_empty=False)
            validate_decimal_text(self.fee.text(), field="Fee", allow_empty=True)
            if not self.rationale.toPlainText().strip():
                raise ValueError("Rationale is required")
            if not self._old_facility_id:
                raise ValueError("No facility to refinance")
        except ValueError as exc:
            self._err.setText(str(exc))
            return
        self.accept()

    def payload(self) -> dict[str, str | None]:
        return {
            "old_facility_id": self._old_facility_id,
            "refinance_date": self.date.text().strip(),
            "repaid_amount_text": self.repaid.text().strip() or None,
            "fee_text": self.fee.text().strip() or None,
            "rationale": self.rationale.toPlainText().strip(),
        }


class RatePathDialog(QtWidgets.QDialog):
    """Variable-rate path editor: one annual rate per instalment index."""

    def __init__(
        self,
        parent: QtWidgets.QWidget | None = None,
        *,
        instalments: int = 4,
        existing: list[dict[str, str]] | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle("Variable-rate path")
        self.setMinimumWidth(480)
        root = QtWidgets.QVBoxLayout(self)
        note = QtWidgets.QLabel(
            "Enter an annual rate for each period (e.g. 0.10). Empty periods stay N/A."
        )
        note.setWordWrap(True)
        note.setObjectName("kvKey")
        root.addWidget(note)
        self.table = QtWidgets.QTableWidget(max(instalments, 1), 3)
        self.table.setHorizontalHeaderLabels(["Period", "Annual rate", "Source"])
        self.table.horizontalHeader().setSectionResizeMode(QtWidgets.QHeaderView.ResizeMode.Stretch)
        by_idx = {int(r["period_index"]): r for r in (existing or [])}
        for i in range(max(instalments, 1)):
            idx = i + 1
            period_item = QtWidgets.QTableWidgetItem(str(idx))
            period_item.setFlags(Qt.ItemFlag.ItemIsEnabled)
            self.table.setItem(i, 0, period_item)
            row = by_idx.get(idx)
            self.table.setItem(
                i, 1, QtWidgets.QTableWidgetItem(row["annual_rate_text"] if row else "")
            )
            self.table.setItem(i, 2, QtWidgets.QTableWidgetItem(row["source"] if row else ""))
        root.addWidget(self.table)
        self._err = QtWidgets.QLabel("")
        self._err.setStyleSheet("color: #B94B50;")
        root.addWidget(self._err)
        btns = QtWidgets.QDialogButtonBox(
            QtWidgets.QDialogButtonBox.StandardButton.Ok
            | QtWidgets.QDialogButtonBox.StandardButton.Cancel
        )
        btns.accepted.connect(self._accept)
        btns.rejected.connect(self.reject)
        root.addWidget(btns)

    def _accept(self) -> None:
        try:
            for i in range(self.table.rowCount()):
                rate_item = self.table.item(i, 1)
                text = rate_item.text() if rate_item else ""
                validate_decimal_text(text, field=f"Period {i + 1} rate", allow_empty=True)
        except ValueError as exc:
            self._err.setText(str(exc))
            return
        self.accept()

    def entries(self) -> list[tuple[int, str, str, str | None, str]]:
        out: list[tuple[int, str, str, str | None, str]] = []
        for i in range(self.table.rowCount()):
            rate_item = self.table.item(i, 1)
            src_item = self.table.item(i, 2)
            rate = rate_item.text().strip() if rate_item else ""
            if not rate:
                continue
            src = src_item.text().strip() if src_item else ""
            out.append((i + 1, rate, "", None, src))
        return out


class CustomFactorDialog(QtWidgets.QDialog):
    def __init__(
        self,
        parent: QtWidgets.QWidget | None = None,
        *,
        current: Decimal | None = None,
    ) -> None:
        super().__init__(parent)
        self.setWindowTitle("Custom CFADS scale factor")
        form = QtWidgets.QFormLayout(self)
        self.factor = QtWidgets.QLineEdit(str(current) if current is not None else "1.0")
        self.rationale = QtWidgets.QLineEdit("Owner custom scenario")
        self._err = QtWidgets.QLabel("")
        self._err.setStyleSheet("color: #B94B50;")
        form.addRow("CFADS scale factor", self.factor)
        form.addRow("Rationale", self.rationale)
        form.addRow(self._err)
        btns = QtWidgets.QDialogButtonBox(
            QtWidgets.QDialogButtonBox.StandardButton.Ok
            | QtWidgets.QDialogButtonBox.StandardButton.Cancel
        )
        btns.accepted.connect(self._accept)
        btns.rejected.connect(self.reject)
        form.addRow(btns)

    def _accept(self) -> None:
        try:
            validate_decimal_text(self.factor.text(), field="Factor", allow_empty=False)
        except ValueError as exc:
            self._err.setText(str(exc))
            return
        self.accept()

    def factor_value(self) -> Decimal:
        return Decimal(self.factor.text().strip())
