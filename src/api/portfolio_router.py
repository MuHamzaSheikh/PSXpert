from datetime import datetime
import uuid
from typing import List, Dict, Any, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import text
from src.database.connection import get_session
from src.auth.security import get_current_user_id

router = APIRouter(prefix="/api/portfolio", tags=["Portfolio"])

class TransactionCreateRequest(BaseModel):
    symbol: str
    company_name: Optional[str] = None
    transaction_type: str = Field(..., description="BUY or SELL")
    shares: int = Field(..., gt=0)
    price_pkr: float = Field(..., gt=0.0)
    transaction_cost: float = Field(default=0.0, ge=0.0)
    transaction_date: Optional[str] = None
    notes: Optional[str] = None

class TransactionResponse(BaseModel):
    id: str
    symbol: str
    company_name: str
    transaction_type: str
    shares: int
    price_pkr: float
    total_amount: float
    transaction_cost: float
    transaction_date: str
    notes: Optional[str] = None
    created_at: str

def ensure_user_portfolio(user_id: str) -> str:
    """Ensures a user has a designated portfolio and returns portfolio_id."""
    session = get_session()
    try:
        row = session.execute(
            text("SELECT id FROM user_portfolios WHERE user_id = :uid LIMIT 1"),
            {"uid": user_id}
        ).fetchone()
        if row:
            return str(row[0])

        new_id = f"port_{uuid.uuid4().hex[:12]}"
        session.execute(
            text("INSERT INTO user_portfolios (id, user_id, portfolio_name) VALUES (:id, :uid, 'Primary PSX Portfolio')"),
            {"id": new_id, "uid": user_id}
        )
        session.commit()
        return new_id
    finally:
        session.close()

def get_latest_market_prices() -> Dict[str, Dict[str, Any]]:
    """Fetches the latest trading price and sector for all PSX stocks."""
    session = get_session()
    try:
        rows = session.execute(text("""
            SELECT s.symbol, c.company_name, c.sector, s.close, s.trading_date
            FROM stock_prices s
            JOIN (
                SELECT symbol, MAX(trading_date) as max_date
                FROM stock_prices
                GROUP BY symbol
            ) latest ON s.symbol = latest.symbol AND s.trading_date = latest.max_date
            JOIN companies c ON s.symbol = c.symbol
        """)).fetchall()

        prices = {}
        for r in rows:
            prices[r[0]] = {
                "symbol": r[0],
                "company_name": r[1],
                "sector": r[2],
                "close": float(r[3]),
                "trading_date": str(r[4])
            }
        return prices
    except Exception as e:
        print(f"Error fetching latest market prices: {e}")
        return {}
    finally:
        session.close()

@router.get("/summary")
def get_user_portfolio_summary(user_id: str = Depends(get_current_user_id)) -> Dict[str, Any]:
    """
    Computes account-specific real-time portfolio holdings, average cost,
    unrealized/realized P&L, and asset allocation based on auditable transactions.
    """
    portfolio_id = ensure_user_portfolio(user_id)
    session = get_session()
    try:
        # Load all transactions ordered chronologically
        tx_rows = session.execute(
            text("""
                SELECT id, symbol, company_name, transaction_type, shares, price_pkr,
                       total_amount, transaction_cost, transaction_date, notes, created_at
                FROM portfolio_transactions
                WHERE user_id = :uid AND portfolio_id = :pid
                ORDER BY transaction_date ASC, created_at ASC
            """),
            {"uid": user_id, "pid": portfolio_id}
        ).fetchall()

        # If empty portfolio
        if not tx_rows:
            return {
                "portfolio_id": portfolio_id,
                "user_id": user_id,
                "summary": {
                    "total_invested": 0.0,
                    "current_value": 0.0,
                    "unrealized_pnl": 0.0,
                    "unrealized_pnl_pct": 0.0,
                    "realized_pnl": 0.0,
                    "total_stocks": 0,
                    "total_shares": 0,
                    "total_transaction_costs": 0.0,
                },
                "holdings": [],
                "analytics": {
                    "sector_allocation": [],
                    "stock_allocation": [],
                    "best_performer": None,
                    "worst_performer": None
                },
                "transaction_count": 0
            }

        market_prices = get_latest_market_prices()

        # Group and compute weighted average cost per symbol
        holdings_map: Dict[str, Dict[str, Any]] = {}
        realized_pnl_total = 0.0
        total_costs_paid = 0.0

        for r in tx_rows:
            sym = r[1]
            c_name = r[2]
            t_type = r[3].upper()
            shares = int(r[4])
            price = float(r[5])
            t_cost = float(r[7] or 0.0)
            total_costs_paid += t_cost

            if sym not in holdings_map:
                holdings_map[sym] = {
                    "symbol": sym,
                    "company_name": c_name,
                    "shares": 0,
                    "total_cost": 0.0,
                    "avg_buy_price": 0.0,
                    "realized_pnl": 0.0,
                }

            h = holdings_map[sym]

            if t_type == "BUY":
                # Average cost including transaction cost
                effective_cost = (shares * price) + t_cost
                new_shares = h["shares"] + shares
                new_total_cost = h["total_cost"] + effective_cost
                h["shares"] = new_shares
                h["total_cost"] = new_total_cost
                h["avg_buy_price"] = new_total_cost / new_shares if new_shares > 0 else 0.0

            elif t_type == "SELL":
                # Calculate realized gain/loss
                if h["shares"] > 0:
                    sold_shares = min(shares, h["shares"])
                    cost_basis = sold_shares * h["avg_buy_price"]
                    revenue = (sold_shares * price) - t_cost
                    gain = revenue - cost_basis
                    h["realized_pnl"] += gain
                    realized_pnl_total += gain

                    remaining_shares = h["shares"] - sold_shares
                    h["shares"] = remaining_shares
                    h["total_cost"] = remaining_shares * h["avg_buy_price"] if remaining_shares > 0 else 0.0
                    if remaining_shares == 0:
                        h["avg_buy_price"] = 0.0

        # Build active holdings list
        active_holdings = []
        total_invested = 0.0
        current_portfolio_value = 0.0
        total_shares_count = 0

        for sym, h in holdings_map.items():
            if h["shares"] <= 0:
                continue

            mp_info = market_prices.get(sym, {})
            current_mkt_price = mp_info.get("close") or h["avg_buy_price"]
            sector = mp_info.get("sector") or "General"
            company_title = mp_info.get("company_name") or h["company_name"]

            val = h["shares"] * current_mkt_price
            unrealized = val - h["total_cost"]
            unrealized_pct = (unrealized / h["total_cost"] * 100) if h["total_cost"] > 0 else 0.0

            total_invested += h["total_cost"]
            current_portfolio_value += val
            total_shares_count += h["shares"]

            active_holdings.append({
                "id": f"hold_{sym}",
                "symbol": sym,
                "company_name": company_title,
                "sector": sector,
                "shares": h["shares"],
                "avg_buy_price": round(h["avg_buy_price"], 2),
                "current_price": round(current_mkt_price, 2),
                "total_cost": round(h["total_cost"], 2),
                "current_value": round(val, 2),
                "unrealized_pnl": round(unrealized, 2),
                "unrealized_pnl_pct": round(unrealized_pct, 2),
                "portfolio_weight_pct": 0.0, # Computed next
                "last_price_date": mp_info.get("trading_date", "Latest")
            })

        # Calculate portfolio weights
        for h in active_holdings:
            h["portfolio_weight_pct"] = round((h["current_value"] / current_portfolio_value * 100), 2) if current_portfolio_value > 0 else 0.0

        # Sort holdings by current value descending
        active_holdings.sort(key=lambda x: x["current_value"], reverse=True)

        total_unrealized_pnl = current_portfolio_value - total_invested
        total_unrealized_pnl_pct = (total_unrealized_pnl / total_invested * 100) if total_invested > 0 else 0.0

        # Analytics: Sector allocation
        sector_totals: Dict[str, float] = {}
        for h in active_holdings:
            sec = h["sector"]
            sector_totals[sec] = sector_totals.get(sec, 0.0) + h["current_value"]

        sector_allocation = [
            {
                "sector": sec,
                "value": round(val, 2),
                "percentage": round((val / current_portfolio_value * 100), 1) if current_portfolio_value > 0 else 0.0
            }
            for sec, val in sorted(sector_totals.items(), key=lambda x: x[1], reverse=True)
        ]

        # Best / Worst performers
        best = max(active_holdings, key=lambda x: x["unrealized_pnl_pct"]) if active_holdings else None
        worst = min(active_holdings, key=lambda x: x["unrealized_pnl_pct"]) if active_holdings else None

        return {
            "portfolio_id": portfolio_id,
            "user_id": user_id,
            "summary": {
                "total_invested": round(total_invested, 2),
                "current_value": round(current_portfolio_value, 2),
                "unrealized_pnl": round(total_unrealized_pnl, 2),
                "unrealized_pnl_pct": round(total_unrealized_pnl_pct, 2),
                "realized_pnl": round(realized_pnl_total, 2),
                "total_stocks": len(active_holdings),
                "total_shares": total_shares_count,
                "total_transaction_costs": round(total_costs_paid, 2),
            },
            "holdings": active_holdings,
            "analytics": {
                "sector_allocation": sector_allocation,
                "stock_allocation": [
                    {"symbol": h["symbol"], "value": h["current_value"], "weight_pct": h["portfolio_weight_pct"]}
                    for h in active_holdings
                ],
                "best_performer": best,
                "worst_performer": worst
            },
            "transaction_count": len(tx_rows)
        }
    finally:
        session.close()

@router.get("/transactions")
def get_user_transactions(
    user_id: str = Depends(get_current_user_id),
    symbol: Optional[str] = None
) -> List[TransactionResponse]:
    """Returns the authenticated user's complete audit trail of buy/sell transactions."""
    portfolio_id = ensure_user_portfolio(user_id)
    session = get_session()
    try:
        sql = """
            SELECT id, symbol, company_name, transaction_type, shares, price_pkr,
                   total_amount, transaction_cost, transaction_date, notes, created_at
            FROM portfolio_transactions
            WHERE user_id = :uid AND portfolio_id = :pid
        """
        params: Dict[str, Any] = {"uid": user_id, "pid": portfolio_id}

        if symbol:
            sql += " AND symbol = :sym"
            params["sym"] = symbol.upper()

        sql += " ORDER BY transaction_date DESC, created_at DESC"
        rows = session.execute(text(sql), params).fetchall()

        return [
            TransactionResponse(
                id=str(r[0]),
                symbol=str(r[1]),
                company_name=str(r[2]),
                transaction_type=str(r[3]),
                shares=int(r[4]),
                price_pkr=float(r[5]),
                total_amount=float(r[6]),
                transaction_cost=float(r[7] or 0.0),
                transaction_date=str(r[8]),
                notes=str(r[9]) if r[9] else None,
                created_at=str(r[10])
            )
            for r in rows
        ]
    finally:
        session.close()

@router.post("/transactions")
def add_portfolio_transaction(
    req: TransactionCreateRequest,
    user_id: str = Depends(get_current_user_id)
) -> Dict[str, Any]:
    """
    Records a genuine buy or sell transaction strictly for the authenticated user.
    Enforces validation on shares and price.
    """
    portfolio_id = ensure_user_portfolio(user_id)
    sym = req.symbol.strip().upper()
    t_type = req.transaction_type.strip().upper()

    if t_type not in ["BUY", "SELL"]:
        raise HTTPException(status_code=400, detail="Transaction type must be BUY or SELL")

    if req.shares <= 0 or req.price_pkr <= 0:
        raise HTTPException(status_code=400, detail="Shares and Price must be strictly positive numbers")

    # Resolve company name if not supplied
    company_name = req.company_name
    session = get_session()
    try:
        if not company_name:
            c_row = session.execute(
                text("SELECT company_name FROM companies WHERE symbol = :sym LIMIT 1"),
                {"sym": sym}
            ).fetchone()
            company_name = c_row[0] if c_row else sym

        # If selling, verify user has sufficient shares
        if t_type == "SELL":
            holdings_check = session.execute(
                text("""
                    SELECT 
                        SUM(CASE WHEN transaction_type = 'BUY' THEN shares ELSE -shares END) as net_shares
                    FROM portfolio_transactions
                    WHERE user_id = :uid AND portfolio_id = :pid AND symbol = :sym
                """),
                {"uid": user_id, "pid": portfolio_id, "sym": sym}
            ).fetchone()
            available = (holdings_check[0] or 0) if holdings_check else 0
            if available < req.shares:
                raise HTTPException(
                    status_code=400,
                    detail=f"Insufficient holdings: You own {available} shares of {sym}, cannot sell {req.shares} shares."
                )

        t_date = req.transaction_date or datetime.now().strftime("%Y-%m-%d")
        total_val = req.shares * req.price_pkr
        tx_id = f"tx_{uuid.uuid4().hex[:12]}"

        session.execute(
            text("""
                INSERT INTO portfolio_transactions (
                    id, user_id, portfolio_id, symbol, company_name, transaction_type,
                    shares, price_pkr, total_amount, transaction_cost, transaction_date, notes
                ) VALUES (
                    :id, :uid, :pid, :sym, :cname, :ttype,
                    :shares, :price, :tot, :cost, :tdate, :notes
                )
            """),
            {
                "id": tx_id,
                "uid": user_id,
                "pid": portfolio_id,
                "sym": sym,
                "cname": company_name,
                "ttype": t_type,
                "shares": req.shares,
                "price": req.price_pkr,
                "tot": total_val,
                "cost": req.transaction_cost,
                "tdate": t_date,
                "notes": req.notes or ""
            }
        )
        session.commit()
        return {"status": "success", "transaction_id": tx_id, "symbol": sym, "type": t_type}
    finally:
        session.close()

@router.delete("/transactions/{transaction_id}")
def delete_portfolio_transaction(
    transaction_id: str,
    user_id: str = Depends(get_current_user_id)
) -> Dict[str, Any]:
    """Deletes a transaction strictly verifying ownership by the authenticated user."""
    portfolio_id = ensure_user_portfolio(user_id)
    session = get_session()
    try:
        # Check ownership
        row = session.execute(
            text("SELECT id FROM portfolio_transactions WHERE id = :tid AND user_id = :uid AND portfolio_id = :pid"),
            {"tid": transaction_id, "uid": user_id, "pid": portfolio_id}
        ).fetchone()

        if not row:
            raise HTTPException(status_code=404, detail="Transaction not found or access denied")

        session.execute(
            text("DELETE FROM portfolio_transactions WHERE id = :tid"),
            {"tid": transaction_id}
        )
        session.commit()
        return {"status": "success", "deleted_id": transaction_id}
    finally:
        session.close()
