#!/usr/bin/env python3
"""
solution.py

Usage:
    python3 solution.py --min-date 2021-01-08 --max-date 2021-05-30 --top 5

This script reads product.csv, store.csv, and sales.csv, builds brand mappings,
and computes product-, brand-, and store-level sales features:
    - raw sales
    - 7-day moving averages (based on previous 7 days)
    - 7-day lagged values

It produces:
    - features.csv: with all calculated features
    - mapes.csv: WMAPE per product-store-brand group, sorted and top-N selected
"""

import argparse
import os
import pandas as pd
import numpy as np


def read_inputs(product_path, sales_path, store_path):
    products = pd.read_csv(product_path)
    sales = pd.read_csv(sales_path)
    stores = pd.read_csv(store_path)
    return products, sales, stores


def prepare_base(products, sales, stores, min_date, max_date):
    # Normalize column names
    products = products.rename(columns={"id": "product_id", "brand": "brand_name"})
    stores = stores.rename(columns={"id": "store_id"})
    sales = sales.rename(columns={"product": "product_id", "store": "store_id", "quantity": "quantity"})

    # Map brand_name to brand_id
    brand_map = products[["brand_name"]].drop_duplicates().reset_index(drop=True)
    brand_map = brand_map.reset_index().rename(columns={"index": "brand_id"})
    products = products.merge(brand_map, on="brand_name", how="left")

    # Merge brand_id into sales
    sales = sales.merge(products[["product_id", "brand_id"]], on="product_id", how="left")
    sales["date"] = pd.to_datetime(sales["date"])

    # Build full product-store-date grid (including a week before min_date)
    product_ids = products["product_id"].unique()
    store_ids = stores["store_id"].unique()
    date_range = pd.date_range(min_date - pd.Timedelta(days=7), max_date)

    grid = pd.MultiIndex.from_product([product_ids, store_ids, date_range],
                                      names=["product_id", "store_id", "date"]).to_frame(index=False)

    base = grid.merge(sales[["product_id", "store_id", "date", "quantity"]],
                      on=["product_id", "store_id", "date"], how="left")
    base["quantity"] = base["quantity"].fillna(0)

    # Add brand info
    base = base.merge(products[["product_id", "brand_id"]], on="product_id", how="left")
    base = base.rename(columns={"quantity": "sales_product"})

    return base


def add_product_features(df):
    def add_feats(group):
        group = group.copy()
        group["MA7_P"] = group["sales_product"].shift(1).rolling(7, min_periods=1).mean()
        group["LAG7_P"] = group["sales_product"].shift(7)
        return group

    return df.groupby(["product_id", "store_id"], group_keys=False).apply(add_feats)


def add_brand_features(df):
    brand_sales = (
        df.groupby(["brand_id", "store_id", "date"], as_index=False)["sales_product"]
        .sum()
        .rename(columns={"sales_product": "sales_brand"})
    )

    def add_feats(group):
        group = group.copy()
        group["MA7_B"] = group["sales_brand"].shift(1).rolling(7, min_periods=1).mean()
        group["LAG7_B"] = group["sales_brand"].shift(7)
        return group

    brand_sales = brand_sales.groupby(["brand_id", "store_id"], group_keys=False).apply(add_feats)
    return df.merge(brand_sales, on=["brand_id", "store_id", "date"], how="left")


def add_store_features(df):
    store_sales = (
        df.groupby(["store_id", "date"], as_index=False)["sales_product"]
        .sum()
        .rename(columns={"sales_product": "sales_store"})
    )

    def add_feats(group):
        group = group.copy()
        group["MA7_S"] = group["sales_store"].shift(1).rolling(7, min_periods=1).mean()
        group["LAG7_S"] = group["sales_store"].shift(7)
        return group

    store_sales = store_sales.groupby("store_id", group_keys=False).apply(add_feats)
    return df.merge(store_sales, on=["store_id", "date"], how="left")


def compute_wmape(df):
    df = df.dropna(subset=["MA7_P"])
    if df.empty:
        return pd.DataFrame(columns=["product_id", "store_id", "brand_id", "WMAPE"])

    def wmape(group):
        actual = group["sales_product"]
        forecast = group["MA7_P"]
        denom = actual.abs().sum()
        return np.nan if denom == 0 else (actual - forecast).abs().sum() / denom

    return df.groupby(["product_id", "store_id", "brand_id"]).apply(wmape).reset_index(name="WMAPE")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--min-date", type=str, default="2021-01-08")
    parser.add_argument("--max-date", type=str, default="2021-05-30")
    parser.add_argument("--top", type=int, default=5)
    parser.add_argument("--product-csv", type=str, default="product.csv")
    parser.add_argument("--sales-csv", type=str, default="sales.csv")
    parser.add_argument("--store-csv", type=str, default="store.csv")
    args = parser.parse_args()

    # Resolve paths (check current dir, then /mnt/data)
    def resolve(path):
        if os.path.exists(path):
            return path
        alt = os.path.join("/mnt/data", path)
        return alt if os.path.exists(alt) else path

    min_date = pd.to_datetime(args.min_date)
    max_date = pd.to_datetime(args.max_date)

    products, sales, stores = read_inputs(resolve(args.product_csv),
                                          resolve(args.sales_csv),
                                          resolve(args.store_csv))

    df = prepare_base(products, sales, stores, min_date, max_date)
    df = add_product_features(df)
    df = add_brand_features(df)
    df = add_store_features(df)

    # Keep only rows inside the requested window
    df = df[(df["date"] >= min_date) & (df["date"] <= max_date)]

    # Final column order
    cols = [
        "product_id", "store_id", "brand_id", "date",
        "sales_product", "MA7_P", "LAG7_P",
        "sales_brand", "MA7_B", "LAG7_B",
        "sales_store", "MA7_S", "LAG7_S"
    ]
    df_out = df[cols].sort_values(["product_id", "brand_id", "store_id", "date"])
    df_out.to_csv("features.csv", index=False)
    print("features.csv written")

    # Compute WMAPE
    wmape_df = compute_wmape(df_out)
    wmape_top = wmape_df.sort_values("WMAPE", ascending=False).head(args.top)
    wmape_top.to_csv("mapes.csv", index=False)
    print("mapes.csv written")


if __name__ == "__main__":
    main()
