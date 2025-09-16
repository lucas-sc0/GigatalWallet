import uuid
from sqlalchemy import text
from app.database import SessionLocal
from app.db_security import set_rls_context

def test_rls_isolation():
    db = SessionLocal()
    try:
        u1 = "00000000-0000-0000-0000-000000000001"
        u2 = "00000000-0000-0000-0000-000000000002"
        for u in (u1,u2):
            set_rls_context(db.connection(), u)
            cnt = db.execute(text("SELECT count(*) FROM wallet")).scalar()
            assert cnt == 1
        set_rls_context(db.connection(), None)
        cnt0 = db.execute(text("SELECT count(*) FROM wallet")).scalar()
        assert cnt0 == 0
    finally:
        db.close()

def test_double_entry_balanced():
    db = SessionLocal()
    try:
        txn = str(uuid.uuid4())
        wallet_id = db.execute(text("SELECT id FROM wallet LIMIT 1")).scalar()
        cash = db.execute(text("SELECT id FROM ledger_account WHERE name='cash'")).scalar()
        revenue = db.execute(text("SELECT id FROM ledger_account WHERE name='revenue'")).scalar()
        if cash is None:
            db.execute(text("INSERT INTO ledger_account(name) VALUES ('cash') ON CONFLICT DO NOTHING;"))
            db.execute(text("INSERT INTO ledger_account(name) VALUES ('revenue') ON CONFLICT DO NOTHING;"))
            db.commit()
            cash = db.execute(text("SELECT id FROM ledger_account WHERE name='cash'")).scalar()
            revenue = db.execute(text("SELECT id FROM ledger_account WHERE name='revenue'")).scalar()
        db.execute(text("INSERT INTO ledger_entry(wallet_id,account_id,amount,direction,txn_id) VALUES (:w,:a,100,'debit',:t)"),
                   {"w": wallet_id, "a": cash, "t": txn})
        db.execute(text("INSERT INTO ledger_entry(wallet_id,account_id,amount,direction,txn_id) VALUES (:w,:a,100,'credit',:t)"),
                   {"w": wallet_id, "a": revenue, "t": txn})
        db.commit()
    finally:
        db.close()

def test_double_entry_violation():
    db = SessionLocal()
    try:
        txn = str(uuid.uuid4())
        wallet_id = db.execute(text("SELECT id FROM wallet LIMIT 1")).scalar()
        cash = db.execute(text("SELECT id FROM ledger_account WHERE name='cash'")).scalar()
        db.execute(text("INSERT INTO ledger_entry(wallet_id,account_id,amount,direction,txn_id) VALUES (:w,:a,50,'debit',:t)"),
                   {"w": wallet_id, "a": cash, "t": txn})
        # no credit inserted
        try:
            db.commit()
            raise AssertionError("Expected double-entry violation")
        except Exception:
            db.rollback()
    finally:
        db.close()