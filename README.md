# Options Cross Scanner deployment package

Mobile-friendly Streamlit prototype comparing public options data from Delta Exchange India and Bybit for BTC, ETH and XAUT. Manual-only; no order placement and no API credentials.

## Run
Python 3.10+:
```bash
python -m venv .venv
# Windows: .venv\\Scripts\\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
streamlit run app.py --server.address 0.0.0.0 --server.port 8501
```
Open `http://<computer-LAN-IP>:8501` on a phone on the same Wi-Fi.

## Online hosting
Deploy this folder to a Python/Streamlit host or VPS. Docker:
```bash
docker build -t options-cross-scanner .
docker run -p 8501:8501 options-cross-scanner
```
For public access, configure HTTPS and access controls. This package does not create hosting or a public URL.

## Official API references
Delta India: `https://docs.delta.exchange/`
- `GET https://api.india.delta.exchange/v2/products`
- `GET /v2/tickers` with option contract types and underlying symbols
- `GET /v2/l2orderbook/{symbol}`

Bybit:
- Instruments: `https://bybit-exchange.github.io/docs/v5/market/instrument`
- Tickers: `https://bybit-exchange.github.io/docs/v5/market/tickers`
- Orderbook: `https://bybit-exchange.github.io/docs/v5/market/orderbook`
- Base: `https://api.bybit.com`

## Method / safeguards
Match key is underlying + expiry + strike + call/put. Then require explicit equality of contract multiplier, contract unit, quote currency and settlement currency. Missing metadata is excluded. `qtyStep` is never assumed to be multiplier. Orderbook VWAP is calculated for the user-entered target quantity on both legs. Estimated fees use editable fee percentages on premium notional, and slippage uses editable basis points per leg. These are rough assumptions, not verified exchange fee formulas.

## Paper-test checklist
1. Compare listed symbol, expiry, strike and option side on both venues.
2. Independently verify quote/settlement currency, contract unit and multiplier.
3. Compare bid/ask and book depth against both exchange UIs.
4. Enter actual taker fee tiers and independently verify each venue's option fee formula.
5. Test tiny target quantities and record full/partial/no-fill simulations for both legs.
6. Record net edge over many refreshes; include transfer, collateral, FX, tax, margin and settlement effects in any real P&L assessment.
7. Never treat a displayed opportunity as a guaranteed fill.

## Not yet verified
The source package has not been run against live exchange responses in this environment and has not been deployed to a public host. API schema details were checked against official docs, but actual live payload field availability may differ. If Bybit does not return an explicit comparable multiplier field, the app intentionally displays no match rather than guessing. XAUT cross-listing and actual fees are not guaranteed.
