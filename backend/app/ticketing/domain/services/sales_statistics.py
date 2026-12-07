from datetime import date, timedelta

from app.shared.domain.models.ticketing import TicketedEvent, TicketPayment
from app.ticketing.domain.models.attendee import OptionSales, TicketSales


def compute_ticket_sales(event: TicketedEvent, payments: list[TicketPayment], today: date) -> TicketSales:
    """Cumulative count of valid tickets per day, from the first order to the end of the event
    (or today if it is not over yet)."""
    if not payments:
        return TicketSales()
    prices = {option.id: option.price for option in event.options}
    payments = sorted(payments, key=lambda p: p.date)
    first_day = payments[0].date.date()
    last_day = max(min(event.end_date.date(), today), first_day)

    by_day: dict[date, list[TicketPayment]] = {}
    for payment in payments:
        by_day.setdefault(payment.date.date(), []).append(payment)

    sold, amount, patron, options = 0, 0.0, 0.0, 0.0
    labels: list[str] = []
    values: list[int] = []
    for offset in range((last_day - first_day).days + 1):
        day = first_day + timedelta(days=offset)
        for payment in by_day.get(day, []):
            if payment.is_valid:
                sold += 1
                amount += payment.amount
                patron += payment.patron_amount
                options += sum(prices.get(option_id, 0.0) for option_id in payment.option_ids)
        labels.append(day.strftime("%d/%m/%Y"))
        values.append(sold)
    return TicketSales(labels, values, sold, round(amount, 2), round(patron, 2), round(options, 2))


def merge_ticket_sales(sales: list[TicketSales]) -> TicketSales:
    """Sum several events' sales on a common day axis; a series that ended keeps its last value."""
    sales = [s for s in sales if s.labels]
    if not sales:
        return TicketSales()
    if len(sales) == 1:
        return sales[0]

    def parse(label: str) -> date:
        day, month, year = label.split("/")
        return date(int(year), int(month), int(day))

    first = min(parse(s.labels[0]) for s in sales)
    last = max(parse(s.labels[-1]) for s in sales)
    series = [dict(zip((parse(label) for label in s.labels), s.values, strict=True)) for s in sales]
    labels: list[str] = []
    values: list[int] = []
    carried = [0] * len(sales)
    for offset in range((last - first).days + 1):
        day = first + timedelta(days=offset)
        for index, points in enumerate(series):
            if day in points:
                carried[index] = points[day]
        labels.append(day.strftime("%d/%m/%Y"))
        values.append(sum(carried))
    return TicketSales(
        labels=labels,
        values=values,
        tickets_sold=sum(s.tickets_sold for s in sales),
        total_amount=round(sum(s.total_amount for s in sales), 2),
        total_patron=round(sum(s.total_patron for s in sales), 2),
        total_options=round(sum(s.total_options for s in sales), 2),
    )


def count_option_sales(event: TicketedEvent, payments: list[TicketPayment]) -> list[OptionSales]:
    counts: dict[int, int] = {}
    for payment in payments:
        if not payment.is_valid:
            continue
        for option_id in payment.option_ids:
            counts[option_id] = counts.get(option_id, 0) + 1
    return [
        OptionSales(option_id=o.id, title=o.title, price=o.price, count=counts[o.id])
        for o in event.options
        if o.id in counts
    ]
