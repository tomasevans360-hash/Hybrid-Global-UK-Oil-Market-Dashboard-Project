import yfinance as yf
import pandas as pd
import requests
from api_key_location import API_KEY

# 1. Get 5 years of daily prices from Yahoo Finance
def get_daily_prices():
    brent = yf.download("BZ=F", period="5y", interval="1d", progress=False)["Close"].squeeze()
    wti = yf.download("CL=F", period="5y", interval="1d", progress=False)["Close"].squeeze()
    
    table = pd.DataFrame()
    table["Brent"] = brent
    table["WTI"] = wti
    table.index = pd.to_datetime(table.index).tz_localize(None)
    table.index.name = "Date"
    
    table = table.ffill().dropna()
    return table

# 2. Get the last 30 days of hourly prices from Yahoo Finance
def get_hourly_prices():
    brent = yf.download("BZ=F", period="30d", interval="1h", progress=False)["Close"].squeeze()
    wti = yf.download("CL=F", period="30d", interval="1h", progress=False)["Close"].squeeze()
    
    table = pd.DataFrame()
    table["Brent"] = brent
    table["WTI"] = wti
    table.index = pd.to_datetime(table.index).tz_localize(None)
    table.index.name = "Date"
    
    table = table.ffill().dropna()
    return table

# 3. Get 10 years (520 weeks) of Friday closing WTI prices to pair with weekly EIA stock data
def get_weekly_wti_prices():
    wti_daily = yf.download("CL=F", period="10y", interval="1d", progress=False)["Close"].squeeze()
    wti_weekly = wti_daily.resample("W-FRI").last().dropna()
    
    table = pd.DataFrame()
    table["Date"] = pd.to_datetime(wti_weekly.index).tz_localize(None)
    table["WTI_Weekly"] = wti_weekly.values
    return table.tail(520).reset_index(drop=True)

# 4. Get 10 years (520 weeks) of weekly U.S. commercial crude oil inventories (EIA API: WCESTUS1)
def get_inventory_data_10y():
    url = (
        f"https://api.eia.gov/v2/petroleum/stoc/wstk/data/"
        f"?api_key={API_KEY}&frequency=weekly&data[0]=value"
        f"&facets[series][]=WCESTUS1&sort[0][column]=period"
        f"&sort[0][direction]=desc&length=520"
    )
    
    response = requests.get(url)
    raw_data = response.json()
    
    rows = raw_data["response"]["data"]
    dates = []
    stocks = []
    
    for row in rows:
        dates.append(row["period"])
        stocks.append(float(row["value"]))
        
    inv_table = pd.DataFrame()
    inv_table["Date"] = pd.to_datetime(dates)
    inv_table["Inventory"] = stocks
    inv_table = inv_table.sort_values("Date").reset_index(drop=True)
    return inv_table

# 5. Get 10 years (520 weeks) of weekly Cushing, OK WTI Hub crude inventories (EIA API: W_EPC0_SAX_YCUOK_MBBL)
def get_cushing_inventory_data_10y():
    url = (
        f"https://api.eia.gov/v2/petroleum/stoc/wstk/data/"
        f"?api_key={API_KEY}&frequency=weekly&data[0]=value"
        f"&facets[series][]=W_EPC0_SAX_YCUOK_MBBL&sort[0][column]=period"
        f"&sort[0][direction]=desc&length=520"
    )
    
    response = requests.get(url)
    raw_data = response.json()
    
    rows = raw_data["response"]["data"]
    dates = []
    stocks = []
    
    for row in rows:
        dates.append(row["period"])
        stocks.append(float(row["value"]))
        
    cushing_table = pd.DataFrame()
    cushing_table["Date"] = pd.to_datetime(dates)
    cushing_table["Cushing_Inventory"] = stocks
    cushing_table = cushing_table.sort_values("Date").reset_index(drop=True)
    return cushing_table

# 6. Get 10 years (520 weeks) of U.S. Weekly Field Production of Crude Oil (EIA API: WCRFPUS2)
def get_production_data():
    url = (
        f"https://api.eia.gov/v2/petroleum/sum/sndw/data/"
        f"?api_key={API_KEY}&frequency=weekly&data[0]=value"
        f"&facets[series][]=WCRFPUS2&sort[0][column]=period"
        f"&sort[0][direction]=desc&length=520"
    )
    
    response = requests.get(url)
    raw_data = response.json()
    
    rows = raw_data["response"]["data"]
    dates = []
    production = []
    
    for row in rows:
        dates.append(row["period"])
        production.append(float(row["value"]))
        
    prod_table = pd.DataFrame()
    prod_table["Date"] = pd.to_datetime(dates)
    prod_table["Production (Thousand Barrels/Day)"] = production
    prod_table = prod_table.sort_values("Date").reset_index(drop=True)
    return prod_table

# 7. Get 5 years (~1,260 trading days) of official WTI Month 1 (RCLC1) and Month 3 (RCLC3) futures from EIA API
def get_curve_structure_data():
    url_m1 = (
        f"https://api.eia.gov/v2/petroleum/pri/fut/data/"
        f"?api_key={API_KEY}&frequency=daily&data[0]=value"
        f"&facets[series][]=RCLC1&sort[0][column]=period"
        f"&sort[0][direction]=desc&length=1260"
    )
    url_m3 = (
        f"https://api.eia.gov/v2/petroleum/pri/fut/data/"
        f"?api_key={API_KEY}&frequency=daily&data[0]=value"
        f"&facets[series][]=RCLC3&sort[0][column]=period"
        f"&sort[0][direction]=desc&length=1260"
    )
    
    # Pull WTI Contract 1 (M1)
    res_m1 = requests.get(url_m1).json()
    rows_m1 = res_m1["response"]["data"]
    dates_m1 = []
    prices_m1 = []
    for row in rows_m1:
        dates_m1.append(row["period"])
        prices_m1.append(float(row["value"]))
        
    m1_table = pd.DataFrame()
    m1_table["Date"] = pd.to_datetime(dates_m1)
    m1_table["WTI_M1"] = prices_m1
    
    # Pull WTI Contract 3 (M3)
    res_m3 = requests.get(url_m3).json()
    rows_m3 = res_m3["response"]["data"]
    dates_m3 = []
    prices_m3 = []
    for row in rows_m3:
        dates_m3.append(row["period"])
        prices_m3.append(float(row["value"]))
        
    m3_table = pd.DataFrame()
    m3_table["Date"] = pd.to_datetime(dates_m3)
    m3_table["WTI_M3"] = prices_m3
    
    # Merge M1 and M3 on Date
    curve_table = pd.merge(m1_table, m3_table, on="Date", how="inner")
    curve_table = curve_table.sort_values("Date").reset_index(drop=True)
    return curve_table