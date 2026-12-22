from sqlalchemy import Numeric

MONEY = Numeric(12, 2)
"""Column type of every amount: exact, in euros and cents."""
