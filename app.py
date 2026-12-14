import re,time,requests,streamlit as st
from streamlit_autorefresh import st_autorefresh
from datetime import datetime,timezone
from concurrent.futures import ThreadPoolExecutor

D="https://api.india.delta.exchange"; B="https://api.bybit.com"
A=["BTC","ETH","XAUT"]; H={"Accept":"application/json","User-Agent":"options-cross-scanner/0.1"}
st.set_page_config(page_title="Options Cross Scanner",layout="wide")
st.title("Options Cross Scanner")
st.caption("Delta Exchange India ↔ Bybit | BTC • ETH • XAUT | public data only | manual trading")
st_autorefresh(interval=5000, key="market_refresh")
def get(url,p=None):
 r=requests.get(url,params=p,headers=H,timeout=12); r.raise_for_status(); return r.json()
def delta_products():
 out=[]; cur=None
 for _ in range(12):
  p={"page_size":500}
  if cur:p["after"]=cur
  j=get(D+"/v2/products",p); out+=j.get("result",[])
  cur=(j.get("meta") or {}).get("after")
  if not cur:break
 return out
def delta_tickers():
 return get(D+"/v2/tickers",{"contract_types":"call_options,put_options","underlying_asset_symbols":",".join(A)}).get("result",[])
def bybit_instruments():
 out=[]; cur=None
 for _ in range(20):
  p={"category":"option","baseCoin":"All","limit":1000}
  if cur:p["cursor"]=cur
  j=get(B+"/v5/market/instruments-info",p)
  if j.get("retCode")!=0:raise RuntimeError(j.get("retMsg"))
  out+=(j.get("result") or {}).get("list",[])
  cur=(j.get("result") or {}).get("nextPageCursor")
  if not cur:break
 return out
def bybit_tickers(a):
 j=get(B+"/v5/market/tickers",{"category":"option","baseCoin":a})
 if j.get("retCode")!=0:raise RuntimeError(j.get("retMsg"))
 return (j.get("result") or {}).get("list",[])
def dk(p):
 m=re.match(r"^([CP])-(BTC|ETH|XAUT)-([0-9.]+)-(\d{6})$",p.get("symbol",""))
 if not m:return None
 try:e=datetime.strptime(m.group(4),"%d%m%y").date().isoformat()
 except ValueError:return None
 return (m.group(2),e,float(m.group(3)),"Call" if m.group(1)=="C" else "Put")
def bk(p):
 m=re.match(r"^(BTC|ETH|XAUT)-(\d{1,2}[A-Z]{3}\d{2})-([0-9.]+)-([CP])(?:-(?:USDT|USDC))?$",p.get("symbol",""))
 if not m:return None
 try:e=datetime.strptime(m.group(2),"%d%b%y").date().isoformat()
 except ValueError:return None
 return (m.group(1),e,float(m.group(3)),"Call" if m.group(4)=="C" else "Put")
def sym(x):return x.get("symbol","") if isinstance(x,dict) else (x or "")
def dvwap(levels,q):
 rem=q;cost=filled=0.
 for p,s in levels:
  take=min(rem,s); cost+=p*take;filled+=take;rem-=take
  if rem<=1e-10:break
 return (cost/filled if filled else None,filled,rem<=1e-9)
def levels_d(book,side):
 return [(float(x["price"]),float(x["size"])) for x in book.get("sell" if side=="a" else "buy",[]) if float(x.get("price",0))>0 and float(x.get("size",0))>0]
def levels_b(book,side):
 return [(float(x[0]),float(x[1])) for x in book.get("a" if side=="a" else "b",[]) if float(x[0])>0 and float(x[1])>0]
def calc(db,bb,q,df,bf,slip):
 out=[]
 for direction,buy,sell,depthok in [
  ("Buy Delta / Sell Bybit",dvwap(levels_d(db,"a"),q),dvwap(levels_b(bb,"b"),q),None),
  ("Buy Bybit / Sell Delta",dvwap(levels_b(bb,"a"),q),dvwap(levels_d(db,"b"),q),None)]:
  bp,_,bok=buy;sp,_,sok=sell
  if bp is None or sp is None:continue
  gross=(sp-bp)*q; fees=(bp+sp)*q*(df+bf)/100
  sl=(bp+sp)*q*slip/10000
  out.append({"Direction":direction,"Buy VWAP":bp,"Sell VWAP":sp,"Gross $":gross,"Fees est. $":fees,
              "Slippage est. $":sl,"Net est. $":gross-fees-sl,"Depth": "Depth-supported estimate" if bok and sok else "Insufficient depth"})
 return out
@st.cache_data(ttl=4,show_spinner=False)
def load():
 with ThreadPoolExecutor(max_workers=3) as ex:
  p=ex.submit(delta_products);t=ex.submit(delta_tickers);i=ex.submit(bybit_instruments)
  ps,ts,ins=p.result(),t.result(),i.result()
  bt={a:bybit_tickers(a) for a in A}
 return ps,ts,ins,bt,time.time()
with st.sidebar:
 st.header("Filters")
 assets=st.multiselect("Assets",A,A); types=st.multiselect("Type",["Call","Put"],["Call","Put"])
 minedge=st.number_input("Minimum net edge ($)",value=0.0)
 minpct=st.number_input("Minimum net edge (%)",value=0.0)
 minprem=st.number_input("Minimum premium ($)",min_value=0.0,value=0.0)
 qty=st.number_input("Target quantity (contracts)",min_value=0.01,value=1.0)
 df=st.number_input("Delta taker fee % (assumption)",min_value=0.0,value=0.05)
 bf=st.number_input("Bybit taker fee % (assumption)",min_value=0.0,value=0.05)
 slip=st.number_input("Slippage allowance bps per leg",min_value=0.0,value=10.0)
 if st.button("Refresh now"):load.clear()
try: products,dticks,bi,bticks,ts=load()
except Exception as e:st.error(f"Public data unavailable: {e}");st.stop()
dprod={p["symbol"]:p for p in products if p.get("contract_type") in ("call_options","put_options")}
dt={x.get("symbol"):x for x in dticks}; bim={x.get("symbol"):x for x in bi}
bt={x.get("symbol"):x for ar in bticks.values() for x in ar}
dm={}; bm={}
for s,p in dprod.items():
 k=dk(p)
 if k and k[0] in assets and k[3] in types and s in dt:dm[k]=(s,p,dt[s])
for s,p in bim.items():
 k=bk(p)
 if k and k[0] in assets and k[3] in types and s in bt:bm[k]=(s,p,bt[s])
rows=[]; common=set(dm)&set(bm)
for k in common:
 ds,dp,dti=dm[k];bs,bp,bti=bm[k]
 # Fail closed: do not infer multiplier from Bybit qtyStep.
 dmult=str(dp.get("contract_value") or ""); bmult=str(bp.get("contractSize") or bp.get("contractValue") or "")
 dunit=str(dp.get("contract_unit_currency") or ""); bunit=str(bp.get("baseCoin") or "")
 dq=sym(dp.get("quoting_asset"));bq=str(bp.get("quoteCoin") or "")
 dset=sym(dp.get("settling_asset"));bset=str(bp.get("settleCoin") or "")
 if not all([dmult,bmult,dunit,bunit,dq,bq,dset,bset]):continue
 if (dmult,dunit,dq,dset)!=(bmult,bunit,bq,bset):continue
 qd=dti.get("quotes") or {}; dask=float(qd.get("best_ask") or 0); bask=float(bti.get("ask1Price") or 0)
 if min(dask,bask)<=0 or min(dask,bask)<minprem:continue
 try:
  with ThreadPoolExecutor(max_workers=2) as ex:
   x=ex.submit(get,D+f"/v2/l2orderbook/{ds}",{"depth":20})
   y=ex.submit(get,B+"/v5/market/orderbook",{"category":"option","symbol":bs,"limit":25})
   db=x.result().get("result") or {}; bj=y.result()
  if bj.get("retCode")!=0:continue
  bb=bj.get("result") or {}
  for c in calc(db,bb,qty,df,bf,slip):
   pct=100*c["Net est. $"]/max(c["Buy VWAP"]*qty,1e-12)
   if c["Net est. $"]<minedge or pct<minpct:continue
   rows.append({"Asset":k[0],"Expiry":k[1],"Strike":k[2],"Type":k[3],"Delta":ds,"Bybit":bs,**c,"Net %":pct})
 except Exception:continue
a,b,c,d=st.columns(4)
a.metric("Matching symbol keys",len(common));b.metric("Strict spec matches",len(set((r["Delta"],r["Bybit"]) for r in rows)))
c.metric("Rows passing filters",len(rows));d.metric("Data cache","4 seconds")
st.caption("Fetched "+datetime.fromtimestamp(ts,timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC"))
st.warning("Depth-supported is not a fill guarantee. Fees are editable premium-notional estimates, not verified exchange fee formulas. No orders are sent.")
if rows:
 rows.sort(key=lambda r:r["Net est. $"],reverse=True);st.dataframe(rows,use_container_width=True,hide_index=True)
else:st.info("No strictly comparable contracts passed the checks. Missing/mismatched contract multiplier or currency metadata is excluded, not guessed.")
st.subheader("Important limitations")
st.markdown("""
- REST polling is cached for about 4 seconds; rate limits, host latency and exchange delays can slow refresh.
- Delta products/tickers/L2 and Bybit instruments/tickers/L2 are read-only public endpoints.
- Bybit `qtyStep` is not treated as a contract multiplier. If the public instrument response does not explicitly expose a comparable multiplier, that contract is omitted.
- XAUT options may not exist on both venues; no common listing is guaranteed.
- Fee model is an editable rough premium-notional percentage. Verify your account-specific fee schedule and exact options fee formula.
- Displayed depth can disappear before an order reaches the matching engine. No execution, account connection or profitability guarantee.
""")
