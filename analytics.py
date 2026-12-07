import pandas as pd

def calculate_metrics(table):
    # Calculate the Brent-WTI Spread (Brent minus WTI) in USD $ / barrel
    table["Brent-WTI Spread"] = table["Brent"] - table["WTI"]
    return table

def calculate_spread_analytics(daily_table):
    # Use the last 252 trading days (1 year) for Z-score and Percentile
    one_year = daily_table["Brent-WTI Spread"].tail(252).dropna()
    
    current_spread = float(one_year.iloc[-1])
    mean_1y = float(one_year.mean())
    std_1y = float(one_year.std())
    
    z_score = (current_spread - mean_1y) / std_1y
    
    # Count how many days over the last year had a spread less than or equal to today
    days_below = (one_year <= current_spread).sum()
    percentile = (days_below / len(one_year)) * 100
    
    if current_spread >= 4.00:
        arb_open = True
        status_text = "OPEN (Wide enough to incentivize US Gulf Coast exports to Europe)"
    else:
        arb_open = False
        status_text = "CLOSED (Below $4.00/bbl transatlantic freight & pipeline threshold)"
        
    return {
        "current_spread": round(current_spread, 2),
        "z_score": round(z_score, 2),
        "percentile": round(percentile, 0),
        "arb_open": arb_open,
        "status_text": status_text
    }

def calculate_build_draw_metrics(inv_df, col_name):
    temp = inv_df.sort_values("Date").reset_index(drop=True).copy()
    
    # Weekly change = this week minus last week
    temp["Weekly_Change"] = temp[col_name].diff()
    temp["Rolling_4W_Avg"] = temp["Weekly_Change"].rolling(4).mean()
    
    latest_change = float(temp["Weekly_Change"].iloc[-1])
    rolling_4w = float(temp["Rolling_4W_Avg"].iloc[-1])
    surprise_delta = latest_change - rolling_4w
    
    if latest_change >= 0:
        latest_type = "BUILD"
    else:
        latest_type = "DRAW"
        
    if rolling_4w >= 0:
        avg_type = "BUILD"
    else:
        avg_type = "DRAW"
        
    return {
        "latest_change": round(latest_change, 0),
        "latest_type": latest_type,
        "rolling_4w": round(rolling_4w, 0),
        "avg_type": avg_type,
        "surprise_delta": round(surprise_delta, 0)
    }

def prepare_5y_seasonal_data(inv_df, col_name):
    temp = inv_df.copy()
    temp["Date"] = pd.to_datetime(temp["Date"])
    temp["Year"] = temp["Date"].dt.year
    temp["Week"] = temp["Date"].dt.isocalendar().week.astype(int)
    
    # Keep standard 52 weeks
    temp = temp[temp["Week"] <= 52]
    
    current_year = int(temp["Year"].max())
    
    # Filter previous 5 years for the historical range
    hist_5y = temp[(temp["Year"] >= current_year - 5) & (temp["Year"] < current_year)]
    
    seasonal_stats = pd.DataFrame()
    seasonal_stats["Min_5Y"] = hist_5y.groupby("Week")[col_name].min()
    seasonal_stats["Max_5Y"] = hist_5y.groupby("Week")[col_name].max()
    seasonal_stats["Avg_5Y"] = hist_5y.groupby("Week")[col_name].mean()
    seasonal_stats = seasonal_stats.reset_index()
    
    # Filter current year line
    curr_year_data = temp[temp["Year"] == current_year]
    curr_year_df = pd.DataFrame()
    curr_year_df["Current_Year"] = curr_year_data.groupby("Week")[col_name].last()
    curr_year_df = curr_year_df.reset_index()
    
    merged = pd.merge(seasonal_stats, curr_year_df, on="Week", how="left")
    return merged, current_year

def calculate_curve_metrics(curve_df):
    df = curve_df.copy()
    df["WTI M1-M3 Spread"] = df["WTI_M1"] - df["WTI_M3"]
    
    latest_m1 = float(df["WTI_M1"].iloc[-1])
    latest_m3 = float(df["WTI_M3"].iloc[-1])
    latest_spread = float(df["WTI M1-M3 Spread"].iloc[-1])
    
    if latest_spread >= 0:
        is_backwardated = True
        regime_text = "BACKWARDATION (Tight Prompt Supply)"
    else:
        is_backwardated = False
        regime_text = "CONTANGO (Oversupply / Storage Economics)"
        
    info = {
        "latest_m1": round(latest_m1, 2),
        "latest_m3": round(latest_m3, 2),
        "wti_spread": round(latest_spread, 2),
        "wti_regime": regime_text,
        "wti_is_backwardated": is_backwardated
    }
    return df, info

def calculate_dislocation_index(inventory_df, weekly_wti_df):
    # Both series use Friday week-ending dates, so we can merge directly on Date
    merged = pd.merge(inventory_df, weekly_wti_df, on="Date", how="inner")
    merged = merged.sort_values("Date").reset_index(drop=True)
    
    # Standardize Inventory (I) and Price (P) into Z-scores
    mean_I = merged["Inventory"].mean()
    std_I = merged["Inventory"].std()
    
    mean_P = merged["WTI_Weekly"].mean()
    std_P = merged["WTI_Weekly"].std()
    
    merged["Z_I"] = (merged["Inventory"] - mean_I) / std_I
    merged["Z_P"] = (merged["WTI_Weekly"] - mean_P) / std_P
    
    # Fundamental Dislocation Index (D_t) = Z_P + Z_I
    merged["D_t"] = merged["Z_P"] + merged["Z_I"]
    
    return merged[["Date", "Inventory", "WTI_Weekly", "D_t"]]