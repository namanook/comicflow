import logging
from dotenv import load_dotenv

load_dotenv()
logging.basicConfig(level=logging.INFO)

try:
    from app.services.session import SessionLocal, init_db
    from app.models.credit_transaction import CreditTransaction
    from app.config import Config
except ImportError as e:
    print(f"❌ Import Error: {e}")
    exit(1)

def verify_ledger():
    print("\n--- 🕵️‍♂️ Verifying Story Ledger ---")
    if not init_db():
        return

    user_id = "ffc7d331-8a6d-4f2c-aa0f-84c5d8a7b1b5"
    
    session = SessionLocal()
    try:
        # Search by user and reason since IDs are complex
        print(f"Searching ledger for User: {user_id}")
        txs = session.query(CreditTransaction).filter_by(user_id=user_id).order_by(CreditTransaction.created_at.desc()).limit(3).all()
        
        if txs:
            for tx in txs:
                print(f"TX ID: {tx.id}")
                print(f"   Reason: {tx.reason}")
                print(f"   Ref ID: {tx.reference_id}")
                print(f"   Amount: {tx.credits}")
                print(f"   Balance After: {tx.balance_after}")
                print("-" * 20)
        else:
            print("❌ No transactions found.")

    except Exception as e:
        print(f"❌ Error: {e}")
    finally:
        session.close()

if __name__ == "__main__":
    verify_ledger()
