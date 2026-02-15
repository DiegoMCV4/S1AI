from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from decimal import Decimal, InvalidOperation
from typing import Dict, List, Tuple


DECIMAL_0 = Decimal("0.00")


@dataclass
class Account:
    code: str
    name: str
    type: str
    group: str
    normal: str


@dataclass
class EntryLine:
    account: str
    debit: Decimal = DECIMAL_0
    credit: Decimal = DECIMAL_0


@dataclass
class JournalEntry:
    entry_date: date
    description: str
    lines: List[EntryLine] = field(default_factory=list)


class Ledger:
    def __init__(self, chart: Dict[str, Account]) -> None:
        self.chart = chart
        self.entries: List[JournalEntry] = []
        self.totals: Dict[str, Tuple[Decimal, Decimal]] = {
            name: (DECIMAL_0, DECIMAL_0) for name in chart
        }

    def add_entry(self, entry: JournalEntry) -> None:
        total_debit = sum(line.debit for line in entry.lines)
        total_credit = sum(line.credit for line in entry.lines)
        if total_debit != total_credit:
            raise ValueError("El asiento no cuadra (debe = haber).")

        for line in entry.lines:
            debit, credit = self.totals[line.account]
            self.totals[line.account] = (debit + line.debit, credit + line.credit)

        self.entries.append(entry)

    def account_balance(self, name: str) -> Decimal:
        debit, credit = self.totals.get(name, (DECIMAL_0, DECIMAL_0))
        normal = self.chart[name].normal
        return debit - credit if normal == "debit" else credit - debit

    def balances_by_group(self, group: str) -> List[Tuple[str, Decimal]]:
        results = []
        for account in self.chart.values():
            if account.group != group:
                continue
            balance = self.account_balance(account.name)
            if balance != DECIMAL_0:
                results.append((account.name, balance))
        return results


def default_chart() -> Dict[str, Account]:
    chart = {
        "Caja": Account("101", "Caja", "asset", "Activo Circulante", "debit"),
        "Bancos": Account("102", "Bancos", "asset", "Activo Circulante", "debit"),
        "Inventarios": Account("103", "Inventarios", "asset", "Activo Circulante", "debit"),
        "Rentas pagadas por anticipado": Account(
            "104", "Rentas pagadas por anticipado", "asset", "Activo Circulante", "debit"
        ),
        "Mobiliario y equipo": Account(
            "150", "Mobiliario y equipo", "asset", "Activo No Circulante", "debit"
        ),
        "Proveedores": Account("201", "Proveedores", "liability", "Pasivo Circulante", "credit"),
        "Anticipo de clientes": Account(
            "202", "Anticipo de clientes", "liability", "Pasivo Circulante", "credit"
        ),
        "Capital social": Account("301", "Capital social", "equity", "Capital", "credit"),
        "Papeleria y utiles": Account(
            "501", "Papeleria y utiles", "expense", "Resultados", "debit"
        ),
    }
    return chart


def parse_amount(raw: str) -> Decimal:
    raw = raw.replace(",", "").strip()
    try:
        value = Decimal(raw)
    except InvalidOperation as exc:
        raise ValueError("Monto invalido.") from exc
    if value <= DECIMAL_0:
        raise ValueError("El monto debe ser mayor que cero.")
    return value.quantize(Decimal("0.01"))


def prompt_amount(label: str) -> Decimal:
    while True:
        raw = input(f"{label}: ")
        try:
            return parse_amount(raw)
        except ValueError as exc:
            print(f"Error: {exc}")


def render_entry(entry: JournalEntry) -> str:
    lines = []
    lines.append("=" * 68)
    lines.append(f"Asiento: {entry.description}")
    lines.append(f"Fecha  : {entry.entry_date.isoformat()}")
    lines.append("".ljust(68, "-"))
    lines.append(f"{'Cuenta':40} {'Debe':12} {'Haber':12}")
    lines.append("".ljust(68, "-"))
    for line in entry.lines:
        debit = f"{line.debit:,.2f}" if line.debit else ""
        credit = f"{line.credit:,.2f}" if line.credit else ""
        lines.append(f"{line.account:40} {debit:>12} {credit:>12}")
    total_debit = sum(line.debit for line in entry.lines)
    total_credit = sum(line.credit for line in entry.lines)
    lines.append("".ljust(68, "-"))
    lines.append(f"{'Totales':40} {total_debit:>12,.2f} {total_credit:>12,.2f}")
    lines.append("=" * 68)
    return "\n".join(lines)


def render_balance_general(ledger: Ledger, empresa: str, fecha: date) -> str:
    lines = []
    lines.append("=" * 72)
    lines.append(empresa.center(72))
    lines.append("Estado de situacion financiera".center(72))
    lines.append(f"Al {fecha.strftime('%d/%m/%Y')}")
    lines.append("=" * 72)
    lines.append("ACTIVO")
    lines.append("-" * 72)

    total_activo = DECIMAL_0
    for group in ["Activo Circulante", "Activo No Circulante"]:
        lines.append(group)
        for name, balance in ledger.balances_by_group(group):
            lines.append(f"  {name:40} {balance:>15,.2f}")
            total_activo += balance
        lines.append("")

    lines.append(f"Total activo{'':28} {total_activo:>15,.2f}")
    lines.append("-" * 72)

    total_pasivo = DECIMAL_0
    lines.append("PASIVO")
    for group in ["Pasivo Circulante", "Pasivo No Circulante"]:
        lines.append(group)
        for name, balance in ledger.balances_by_group(group):
            lines.append(f"  {name:40} {balance:>15,.2f}")
            total_pasivo += balance
        lines.append("")

    total_capital = DECIMAL_0
    lines.append("CAPITAL")
    for name, balance in ledger.balances_by_group("Capital"):
        lines.append(f"  {name:40} {balance:>15,.2f}")
        total_capital += balance

    lines.append("")
    lines.append(f"Total pasivo y capital{'':14} {(total_pasivo + total_capital):>15,.2f}")
    lines.append("=" * 72)
    lines.append("Catalogo de cuentas")
    lines.append("-" * 72)
    for account in ledger.chart.values():
        lines.append(f"{account.code:>4}  {account.name}")
    lines.append("=" * 72)
    return "\n".join(lines)


def export_balance_pdf(output_path: str, content: str) -> None:
    try:
        from reportlab.lib.pagesizes import letter
        from reportlab.pdfgen import canvas
    except ImportError as exc:
        raise RuntimeError(
            "Para exportar a PDF instala reportlab con: pip install reportlab"
        ) from exc

    canvas_pdf = canvas.Canvas(output_path, pagesize=letter)
    width, height = letter
    y = height - 40
    for line in content.splitlines():
        canvas_pdf.drawString(40, y, line)
        y -= 14
        if y < 40:
            canvas_pdf.showPage()
            y = height - 40
    canvas_pdf.save()


def build_opening_entry(ledger: Ledger) -> JournalEntry:
    print("\nAsiento de apertura")
    caja = prompt_amount("Caja")
    bancos = prompt_amount("Bancos")
    inventarios = prompt_amount("Inventarios")
    mobiliario = prompt_amount("Mobiliario y equipo")
    proveedores = prompt_amount("Proveedores (pasivo)")

    total_activos = caja + bancos + inventarios + mobiliario
    capital = total_activos - proveedores
    if capital <= DECIMAL_0:
        raise ValueError("El capital debe ser positivo. Revisa los montos.")

    lines = [
        EntryLine("Caja", debit=caja),
        EntryLine("Bancos", debit=bancos),
        EntryLine("Inventarios", debit=inventarios),
        EntryLine("Mobiliario y equipo", debit=mobiliario),
        EntryLine("Proveedores", credit=proveedores),
        EntryLine("Capital social", credit=capital),
    ]
    return JournalEntry(date.today(), "Asiento de apertura", lines)


def build_cash_purchase() -> JournalEntry:
    print("\nCompra en efectivo")
    total = prompt_amount("Monto de compra")
    lines = [
        EntryLine("Inventarios", debit=total),
        EntryLine("Caja", credit=total),
    ]
    return JournalEntry(date.today(), "Compra en efectivo", lines)


def build_credit_purchase() -> JournalEntry:
    print("\nCompra a credito")
    total = prompt_amount("Monto de compra")
    lines = [
        EntryLine("Inventarios", debit=total),
        EntryLine("Proveedores", credit=total),
    ]
    return JournalEntry(date.today(), "Compra a credito", lines)


def build_mixed_purchase() -> JournalEntry:
    print("\nCompra combinada (efectivo y credito)")
    total = prompt_amount("Monto total")
    efectivo = prompt_amount("Parte en efectivo")
    if efectivo >= total:
        raise ValueError("La parte en efectivo debe ser menor al total.")
    credito = total - efectivo
    lines = [
        EntryLine("Inventarios", debit=total),
        EntryLine("Caja", credit=efectivo),
        EntryLine("Proveedores", credit=credito),
    ]
    return JournalEntry(date.today(), "Compra combinada", lines)


def build_customer_advance() -> JournalEntry:
    print("\nAnticipo de clientes")
    total = prompt_amount("Monto recibido")
    lines = [
        EntryLine("Caja", debit=total),
        EntryLine("Anticipo de clientes", credit=total),
    ]
    return JournalEntry(date.today(), "Anticipo de clientes", lines)


def build_stationery_purchase() -> JournalEntry:
    print("\nCompra de papeleria")
    total = prompt_amount("Monto de compra")
    lines = [
        EntryLine("Papeleria y utiles", debit=total),
        EntryLine("Caja", credit=total),
    ]
    return JournalEntry(date.today(), "Compra de papeleria", lines)


def build_prepaid_rent_payment() -> JournalEntry:
    print("\nPago de rentas pagadas por anticipado")
    total = prompt_amount("Monto de renta")
    lines = [
        EntryLine("Rentas pagadas por anticipado", debit=total),
        EntryLine("Caja", credit=total),
    ]
    return JournalEntry(date.today(), "Rentas pagadas por anticipado", lines)


def show_catalog(chart: Dict[str, Account]) -> None:
    print("\nCatalogo de cuentas")
    print("-" * 42)
    for account in chart.values():
        print(f"{account.code:>4}  {account.name}  ({account.type})")


def main() -> None:
    ledger = Ledger(default_chart())
    empresa = "ByMarket"

    while True:
        print("\n" + "=" * 64)
        print("Menu principal")
        print("1. Asiento de apertura")
        print("2. Compra en efectivo")
        print("3. Compra a credito")
        print("4. Compra combinada")
        print("5. Anticipo de clientes")
        print("6. Compra de papeleria")
        print("7. Rentas pagadas por anticipado")
        print("8. Ver catalogo de cuentas")
        print("9. Mostrar balance general")
        print("10. Exportar balance a PDF")
        print("11. Ver asientos registrados")
        print("0. Salir")
        choice = input("Selecciona una opcion: ").strip()

        try:
            if choice == "1":
                entry = build_opening_entry(ledger)
                ledger.add_entry(entry)
                print(render_entry(entry))
            elif choice == "2":
                entry = build_cash_purchase()
                ledger.add_entry(entry)
                print(render_entry(entry))
            elif choice == "3":
                entry = build_credit_purchase()
                ledger.add_entry(entry)
                print(render_entry(entry))
            elif choice == "4":
                entry = build_mixed_purchase()
                ledger.add_entry(entry)
                print(render_entry(entry))
            elif choice == "5":
                entry = build_customer_advance()
                ledger.add_entry(entry)
                print(render_entry(entry))
            elif choice == "6":
                entry = build_stationery_purchase()
                ledger.add_entry(entry)
                print(render_entry(entry))
            elif choice == "7":
                entry = build_prepaid_rent_payment()
                ledger.add_entry(entry)
                print(render_entry(entry))
            elif choice == "8":
                show_catalog(ledger.chart)
            elif choice == "9":
                content = render_balance_general(ledger, empresa, date.today())
                print(content)
            elif choice == "10":
                content = render_balance_general(ledger, empresa, date.today())
                output_path = "balance_general.pdf"
                export_balance_pdf(output_path, content)
                print(f"PDF generado: {output_path}")
            elif choice == "11":
                if not ledger.entries:
                    print("No hay asientos registrados.")
                for entry in ledger.entries:
                    print(render_entry(entry))
            elif choice == "0":
                print("Hasta luego.")
                break
            else:
                print("Opcion no valida.")
        except Exception as exc:
            print(f"Error: {exc}")


if __name__ == "__main__":
    main()
