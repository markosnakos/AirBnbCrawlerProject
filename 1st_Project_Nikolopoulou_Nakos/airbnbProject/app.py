import streamlit as st
import pandas as pd
import plotly.express as px
from collections import Counter
import re
import numpy as np

from sklearn.model_selection import train_test_split
from sklearn.compose import ColumnTransformer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder
from sklearn.impute import SimpleImputer
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score

st.set_page_config(page_title="AirBnB Θεσσαλονίκη", layout="wide")
st.title("AirBnB Analysis - Θεσσαλονίκη (Team B)")

# -----------------------------
# ΦΟΡΤΩΣΗ & ΚΑΘΑΡΙΣΜΟΣ ΔΕΔΟΜΕΝΩΝ
# -----------------------------
@st.cache_data
def load_data():
    df = pd.read_csv("airbnb_listings_filtered.csv", encoding="utf-8-sig")

    # Numeric conversions
    numeric_cols = [
        "price_per_night", "rating", "reviews",
        "guests", "bedrooms", "beds",
        "latitude", "longitude"
    ]
    for col in numeric_cols:
        df[col] = pd.to_numeric(df[col], errors="coerce")

    # Baths cleaning
    def clean_baths(x):
        if pd.isna(x):
            return None
        x = str(x).strip().lower().replace(",", ".")
        if x == "shared":
            return 0.5
        try:
            return float(x)
        except ValueError:
            return None

    df["baths"] = df["baths"].apply(clean_baths)

    # Yes/No helper columns
    df["superhost_num"] = df["superhost"].fillna("").astype(str).str.strip().str.lower().map({
        "yes": 1, "no": 0
    })

    df["guest_favourite_num"] = df["guest_favourite"].fillna("").astype(str).str.strip().str.lower().map({
        "yes": 1, "no": 0
    })

    df["superhost_num"] = df["superhost_num"].fillna(0)
    df["guest_favourite_num"] = df["guest_favourite_num"].fillna(0)

    # Characteristics list
    def split_characteristics(x):
        if pd.isna(x):
            return []
        return [c.strip() for c in str(x).split("|") if c.strip()]

    df["characteristics_list"] = df["characteristics"].apply(split_characteristics)

    return df


def safe_feature_name(text):
    text = str(text).strip().lower()
    text = re.sub(r"[^a-zA-Z0-9α-ωΑ-Ω]+", "_", text)
    text = re.sub(r"_+", "_", text).strip("_")
    return text


@st.cache_data
def build_ml_dataset(df, min_char_freq=5):
    ml_df = df.copy()
    ml_df = ml_df.dropna(subset=["price_per_night"]).copy()

    all_chars = []
    for lst in ml_df["characteristics_list"]:
        all_chars.extend(lst)

    char_counts = Counter(all_chars)
    selected_chars = [char for char, count in char_counts.items() if count >= min_char_freq]

    char_col_map = {}
    for char in selected_chars:
        col_name = f"char_{safe_feature_name(char)}"
        char_col_map[char] = col_name
        ml_df[col_name] = ml_df["characteristics_list"].apply(lambda lst: 1 if char in lst else 0)

    return ml_df, selected_chars, char_col_map


@st.cache_resource
def train_price_model(df):
    ml_df, selected_chars, char_col_map = build_ml_dataset(df)

    numeric_features = [
        "guests", "bedrooms", "beds", "baths",
        "rating", "reviews",
        "latitude", "longitude",
        "superhost_num", "guest_favourite_num"
    ]

    categorical_features = ["location"]
    amenity_features = list(char_col_map.values())

    feature_columns = numeric_features + categorical_features + amenity_features
    feature_columns = [col for col in feature_columns if col in ml_df.columns]

    X = ml_df[feature_columns].copy()
    y = ml_df["price_per_night"].copy()

    X_train, X_test, y_train, y_test = train_test_split(
        X, y, test_size=0.2, random_state=42
    )

    numeric_in_X = [c for c in numeric_features if c in X.columns]
    categorical_in_X = [c for c in categorical_features if c in X.columns]
    amenities_in_X = [c for c in amenity_features if c in X.columns]

    numeric_transformer = Pipeline(steps=[
        ("imputer", SimpleImputer(strategy="median"))
    ])

    categorical_transformer = Pipeline(steps=[
        ("imputer", SimpleImputer(strategy="most_frequent")),
        ("onehot", OneHotEncoder(handle_unknown="ignore"))
    ])

    preprocessor = ColumnTransformer(
        transformers=[
            ("num", numeric_transformer, numeric_in_X),
            ("cat", categorical_transformer, categorical_in_X),
            ("amenities", "passthrough", amenities_in_X),
        ]
    )

    model = RandomForestRegressor(
        n_estimators=300,
        min_samples_leaf=2,
        random_state=42,
        n_jobs=-1
    )

    pipeline = Pipeline(steps=[
        ("preprocessor", preprocessor),
        ("model", model)
    ])

    pipeline.fit(X_train, y_train)
    preds = pipeline.predict(X_test)

    mae = mean_absolute_error(y_test, preds)
    rmse = np.sqrt(mean_squared_error(y_test, preds))
    r2 = r2_score(y_test, preds)

    return {
        "pipeline": pipeline,
        "X_test": X_test,
        "y_test": y_test,
        "preds": preds,
        "mae": mae,
        "rmse": rmse,
        "r2": r2,
        "selected_chars": selected_chars,
        "char_col_map": char_col_map,
        "feature_columns": feature_columns,
        "train_df": ml_df
    }


df = load_data()
ml_artifacts = train_price_model(df)

# -----------------------------
# SIDEBAR FILTERS
# -----------------------------
st.sidebar.header("🔍 Φίλτρα")

locations = ["Όλες"] + sorted(df["location"].dropna().unique().tolist())
selected_location = st.sidebar.selectbox("Περιοχή", locations)

price_min = int(df["price_per_night"].dropna().min()) if df["price_per_night"].dropna().shape[0] > 0 else 0
price_max = int(df["price_per_night"].dropna().max()) if df["price_per_night"].dropna().shape[0] > 0 else 100

selected_price = st.sidebar.slider(
    "Εύρος τιμής/νύχτα (€)",
    min_value=price_min,
    max_value=price_max,
    value=(price_min, price_max)
)

if selected_location != "Όλες":
    df_filtered = df[df["location"] == selected_location].copy()
else:
    df_filtered = df.copy()

df_filtered = df_filtered[
    (df_filtered["price_per_night"].isna()) |
    (
        (df_filtered["price_per_night"] >= selected_price[0]) &
        (df_filtered["price_per_night"] <= selected_price[1])
    )
].copy()

st.sidebar.markdown(f"**Σύνολο listings: {len(df_filtered)}**")

# -----------------------------
# OVERVIEW METRICS
# -----------------------------
colA, colB, colC, colD = st.columns(4)

colA.metric("Listings", len(df_filtered))
colB.metric(
    "Μέση Τιμή/νύχτα",
    f"€{df_filtered['price_per_night'].mean():.0f}" if df_filtered["price_per_night"].notna().any() else "-"
)
colC.metric(
    "Μέσο Rating",
    f"{df_filtered['rating'].mean():.2f}" if df_filtered["rating"].notna().any() else "-"
)
colD.metric(
    "Μέσος Αριθμός Κριτικών",
    f"{df_filtered['reviews'].mean():.0f}" if df_filtered["reviews"].notna().any() else "-"
)

st.markdown("---")

# -----------------------------
# TABS
# -----------------------------
tab1, tab2, tab3, tab4, tab5, tab6 = st.tabs([
    "📊 Q1: Correlation Matrix",
    "⭐ Q2: Top/Bottom 10",
    "🏷️ Q3: Characteristics",
    "📈 Q4: General Statistics",
    "🗺️ Q5: Map",
    "🤖 ML: Price Estimator"
])

# ==============================
# Q1: CORRELATION MATRIX
# ==============================
with tab1:
    st.header("📊 Q1: Correlation Matrix - Τύπος Ακινήτου & Τιμή")

    corr_cols = ["price_per_night", "guests", "bedrooms", "beds", "baths"]
    df_corr = df_filtered[corr_cols].dropna()

    if len(df_corr) > 1:
        corr_matrix = df_corr.corr(numeric_only=True)

        fig = px.imshow(
            corr_matrix,
            text_auto=".2f",
            color_continuous_scale="RdBu_r",
            zmin=-1,
            zmax=1,
            title=f"Correlation Matrix ({selected_location})",
            width=700,
            height=550
        )
        fig.update_layout(font=dict(size=14))
        st.plotly_chart(fig, use_container_width=True)

        st.subheader("📋 Τιμές Correlation")
        st.dataframe(
            corr_matrix.style.format("{:.3f}").background_gradient(cmap="RdBu_r"),
            use_container_width=True
        )
    else:
        st.warning("Δεν υπάρχουν αρκετά δεδομένα για correlation matrix.")


# ==============================
# Q2: TOP-10 / BOTTOM-10
# ==============================
with tab2:
    st.header("⭐ Q2: Top-10 & Bottom-10 Rated Stays")
    st.markdown("Συνδυασμός rating και αριθμού reviews για πιο αξιόπιστη κατάταξη (Bayesian score).")

    df_rated = df_filtered.dropna(subset=["rating", "reviews"]).copy()
    df_rated = df_rated[df_rated["reviews"] > 0].copy()

    if len(df_rated) > 0:
        C = df_rated["rating"].mean()
        m = df_rated["reviews"].quantile(0.25)

        if pd.isna(m):
            m = 0

        df_rated["score"] = (
            (df_rated["reviews"] / (df_rated["reviews"] + m)) * df_rated["rating"] +
            (m / (df_rated["reviews"] + m)) * C
        )

        top10 = df_rated.nlargest(10, "score")[
            ["title", "location", "rating", "reviews", "score", "price_per_night"]
        ].reset_index(drop=True)

        bottom10 = df_rated.nsmallest(10, "score")[
            ["title", "location", "rating", "reviews", "score", "price_per_night"]
        ].reset_index(drop=True)

        top10["title_short"] = top10["title"].fillna("").astype(str).str.slice(0, 45)
        bottom10["title_short"] = bottom10["title"].fillna("").astype(str).str.slice(0, 45)

        col1, col2 = st.columns(2)

        with col1:
            st.subheader("🏆 Top-10")
            fig_top = px.bar(
                top10,
                x="score",
                y="title_short",
                orientation="h",
                color="score",
                color_continuous_scale="Greens",
                hover_data=["location", "rating", "reviews", "price_per_night"],
                title="Top-10 Rated Stays"
            )
            fig_top.update_layout(yaxis={"categoryorder": "total ascending"}, height=500)
            st.plotly_chart(fig_top, use_container_width=True)

            st.dataframe(
                top10[["title", "location", "rating", "reviews", "score", "price_per_night"]].rename(
                    columns={
                        "title": "Title",
                        "location": "Location",
                        "rating": "Rating",
                        "reviews": "Reviews",
                        "score": "Score",
                        "price_per_night": "Price/Night"
                    }
                ),
                use_container_width=True
            )

        with col2:
            st.subheader("📉 Bottom-10")
            fig_bot = px.bar(
                bottom10,
                x="score",
                y="title_short",
                orientation="h",
                color="score",
                color_continuous_scale="Reds_r",
                hover_data=["location", "rating", "reviews", "price_per_night"],
                title="Bottom-10 Rated Stays"
            )
            fig_bot.update_layout(yaxis={"categoryorder": "total descending"}, height=500)
            st.plotly_chart(fig_bot, use_container_width=True)

            st.dataframe(
                bottom10[["title", "location", "rating", "reviews", "score", "price_per_night"]].rename(
                    columns={
                        "title": "Title",
                        "location": "Location",
                        "rating": "Rating",
                        "reviews": "Reviews",
                        "score": "Score",
                        "price_per_night": "Price/Night"
                    }
                ),
                use_container_width=True
            )
    else:
        st.warning("Δεν υπάρχουν αρκετά δεδομένα για κατάταξη.")

# ==============================
# Q3: CHARACTERISTICS
# ==============================
with tab3:
    st.header("🏷️ Q3: Most Common Characteristics & Correlation με Rating")

    df_chars = df_filtered.dropna(subset=["characteristics"]).copy()

    if len(df_chars) > 0:
        all_chars = []
        for char_list in df_chars["characteristics_list"]:
            all_chars.extend(char_list)

        char_counts = Counter(all_chars)

        top_n = st.slider("Αριθμός top characteristics", 5, 30, 15)
        top_chars = dict(char_counts.most_common(top_n))

        if len(top_chars) > 0:
            fig_chars = px.bar(
                x=list(top_chars.values()),
                y=list(top_chars.keys()),
                orientation="h",
                title=f"Top-{top_n} Most Common Characteristics",
                labels={"x": "Αριθμός Listings", "y": "Characteristic"},
                color=list(top_chars.values()),
                color_continuous_scale="Blues"
            )
            fig_chars.update_layout(yaxis={"categoryorder": "total ascending"}, height=600)
            st.plotly_chart(fig_chars, use_container_width=True)

            st.subheader("📊 Συσχέτιση Characteristics με Rating")

            df_chars_rating = df_chars.dropna(subset=["rating"]).copy()

            if len(df_chars_rating) > 0:
                char_rating = []

                for char in list(top_chars.keys()):
                    df_chars_rating[f"has_{char}"] = df_chars_rating["characteristics_list"].apply(
                        lambda lst: 1 if char in lst else 0
                    )

                    avg_rating_with = df_chars_rating[df_chars_rating[f"has_{char}"] == 1]["rating"].mean()
                    avg_rating_without = df_chars_rating[df_chars_rating[f"has_{char}"] == 0]["rating"].mean()

                    if pd.notna(avg_rating_with) and pd.notna(avg_rating_without):
                        char_rating.append({
                            "Characteristic": char,
                            "Avg Rating With": round(avg_rating_with, 3),
                            "Avg Rating Without": round(avg_rating_without, 3),
                            "Rating Difference": round(avg_rating_with - avg_rating_without, 3)
                        })

                char_rating_df = pd.DataFrame(char_rating).sort_values("Rating Difference", ascending=False)

                if not char_rating_df.empty:
                    fig_corr = px.bar(
                        char_rating_df,
                        x="Rating Difference",
                        y="Characteristic",
                        orientation="h",
                        color="Rating Difference",
                        color_continuous_scale="RdYlGn",
                        title="Διαφορά Rating (με vs χωρίς το characteristic)"
                    )
                    fig_corr.update_layout(yaxis={"categoryorder": "total ascending"}, height=600)
                    st.plotly_chart(fig_corr, use_container_width=True)

                    st.dataframe(char_rating_df, use_container_width=True)
                else:
                    st.info("Δεν βρέθηκαν αρκετά δεδομένα για συσχέτιση characteristics με rating.")
            else:
                st.warning("Δεν υπάρχουν ratings για ανάλυση characteristics.")
        else:
            st.warning("Δεν βρέθηκαν characteristics.")
    else:
        st.warning("Δεν υπάρχουν δεδομένα characteristics.")

# ==============================
# Q4: GENERAL STATISTICS
# ==============================
with tab4:
    st.header("📈 Q4: Γενικά Στατιστικά ανά Περιοχή")

    stats_df = df.groupby("location").agg(
        listings=("title", "count"),
        avg_price=("price_per_night", "mean"),
        avg_rating=("rating", "mean"),
        avg_reviews=("reviews", "mean"),
        avg_guests=("guests", "mean"),
        avg_bedrooms=("bedrooms", "mean"),
        avg_beds=("beds", "mean"),
        avg_baths=("baths", "mean"),
        superhost_pct=("superhost_num", "mean"),
        guest_favourite_pct=("guest_favourite_num", "mean")
    ).reset_index()

    stats_df["superhost_pct"] = stats_df["superhost_pct"] * 100
    stats_df["guest_favourite_pct"] = stats_df["guest_favourite_pct"] * 100

    stats_df = stats_df.rename(columns={
        "location": "Περιοχή",
        "listings": "Listings",
        "avg_price": "Μέση Τιμή/νύχτα",
        "avg_rating": "Μέσο Rating",
        "avg_reviews": "Μέσος Αριθμός Κριτικών",
        "avg_guests": "Μέσοι Guests",
        "avg_bedrooms": "Μέσα Bedrooms",
        "avg_beds": "Μέσα Beds",
        "avg_baths": "Μέσα Baths",
        "superhost_pct": "Superhost %",
        "guest_favourite_pct": "Guest Favourite %"
    })

    st.subheader("📋 Συγκεντρωτικός Πίνακας")
    st.dataframe(stats_df.round(2), use_container_width=True)

    col1, col2 = st.columns(2)

    with col1:
        fig_price = px.bar(
            stats_df,
            x="Περιοχή",
            y="Μέση Τιμή/νύχτα",
            color="Περιοχή",
            title="Μέση Τιμή ανά Περιοχή"
        )
        st.plotly_chart(fig_price, use_container_width=True)

    with col2:
        fig_rating = px.bar(
            stats_df,
            x="Περιοχή",
            y="Μέσο Rating",
            color="Περιοχή",
            title="Μέσο Rating ανά Περιοχή"
        )
        st.plotly_chart(fig_rating, use_container_width=True)

    st.markdown("---")
    st.subheader("Αναλυτικά ανά Περιοχή")

    for loc in df["location"].dropna().unique():
        df_loc = df[df["location"] == loc]

        st.subheader(f"📍 {loc} ({len(df_loc)} listings)")

        col1, col2, col3, col4, col5 = st.columns(5)
        col1.metric("Μέση Τιμή/νύχτα", f"€{df_loc['price_per_night'].mean():.0f}" if df_loc["price_per_night"].notna().any() else "-")
        col2.metric("Μέσο Rating", f"{df_loc['rating'].mean():.2f}" if df_loc["rating"].notna().any() else "-")
        col3.metric("Μέσος Αριθμός Κριτικών", f"{df_loc['reviews'].mean():.0f}" if df_loc["reviews"].notna().any() else "-")
        col4.metric("Superhost %", f"{(df_loc['superhost_num'].mean() * 100):.0f}%" if df_loc["superhost_num"].notna().any() else "-")
        col5.metric("Guest Favourite %", f"{(df_loc['guest_favourite_num'].mean() * 100):.0f}%" if df_loc["guest_favourite_num"].notna().any() else "-")

        col6, col7 = st.columns(2)

        with col6:
            fig_hist_price = px.histogram(
                df_loc.dropna(subset=["price_per_night"]),
                x="price_per_night",
                nbins=15,
                title=f"Κατανομή Τιμών - {loc}"
            )
            st.plotly_chart(fig_hist_price, use_container_width=True)

        with col7:
            fig_hist_rating = px.histogram(
                df_loc.dropna(subset=["rating"]),
                x="rating",
                nbins=10,
                title=f"Κατανομή Ratings - {loc}"
            )
            st.plotly_chart(fig_hist_rating, use_container_width=True)

        st.markdown("---")

# ==============================
# Q5: MAP
# ==============================
with tab5:
    st.header("🗺️ Q5: Χάρτης Properties ανά Περιοχή")

    df_map = df_filtered.dropna(subset=["latitude", "longitude"]).copy()

    if len(df_map) > 0:
        fig_map = px.scatter_mapbox(
            df_map,
            lat="latitude",
            lon="longitude",
            color="location",
            hover_name="title",
            hover_data={
                "price_per_night": True,
                "rating": True,
                "reviews": True,
                "host_name": True,
                "superhost": True,
                "guest_favourite": True,
                "guests": True,
                "bedrooms": True,
                "beds": True,
                "baths": True,
                "latitude": False,
                "longitude": False,
            },
            zoom=12,
            height=650,
            title="AirBnB Properties - Θεσσαλονίκη"
        )
        fig_map.update_layout(mapbox_style="open-street-map")
        fig_map.update_layout(margin={"r": 0, "t": 40, "l": 0, "b": 0})
        st.plotly_chart(fig_map, use_container_width=True)

        st.subheader("📋 Λίστα Properties")
        st.dataframe(
            df_map[[
                "title", "location", "price_per_night", "rating", "reviews",
                "host_name", "superhost", "guest_favourite",
                "guests", "bedrooms", "beds", "baths", "url"
            ]].rename(columns={
                "title": "Τίτλος",
                "location": "Περιοχή",
                "price_per_night": "Τιμή/νύχτα",
                "rating": "Rating",
                "reviews": "Κριτικές",
                "host_name": "Οικοδεσπότης",
                "superhost": "Superhost",
                "guest_favourite": "Guest Favourite",
                "guests": "Guests",
                "bedrooms": "Bedrooms",
                "beds": "Beds",
                "baths": "Baths",
                "url": "URL"
            }),
            use_container_width=True
        )
    else:
        st.warning("Δεν υπάρχουν δεδομένα για χάρτη.")

# ==============================
# Q6: ML PRICE ESTIMATOR
# ==============================
with tab6:
    st.header("🤖 ML Price Estimator")
    st.markdown("Εκτίμηση τιμής/νύχτα με βάση τα χαρακτηριστικά του καταλύματος.")

    mae = ml_artifacts["mae"]
    rmse = ml_artifacts["rmse"]
    r2 = ml_artifacts["r2"]

    c1, c2, c3 = st.columns(3)
    c1.metric("MAE", f"€{mae:.2f}")
    c2.metric("RMSE", f"€{rmse:.2f}")
    c3.metric("R²", f"{r2:.3f}")

    st.subheader("Actual vs Predicted")
    eval_df = pd.DataFrame({
        "Actual Price": ml_artifacts["y_test"].values,
        "Predicted Price": ml_artifacts["preds"]
    })

    fig_eval = px.scatter(
        eval_df,
        x="Actual Price",
        y="Predicted Price",
        title="Actual vs Predicted Price"
    )
    st.plotly_chart(fig_eval, use_container_width=True)

    st.markdown("---")
    st.subheader("Δώσε χαρακτηριστικά για πρόβλεψη τιμής")

    train_df = ml_artifacts["train_df"]
    selected_chars = ml_artifacts["selected_chars"]
    char_col_map = ml_artifacts["char_col_map"]
    pipeline = ml_artifacts["pipeline"]

    with st.form("prediction_form"):
        col1, col2 = st.columns(2)

        with col1:
            location_input = st.selectbox(
                "Περιοχή",
                sorted(df["location"].dropna().unique().tolist())
            )
            guests_input = st.number_input("Guests", min_value=1, max_value=20, value=2)
            bedrooms_input = st.number_input("Bedrooms", min_value=0, max_value=10, value=1)
            beds_input = st.number_input("Beds", min_value=1, max_value=20, value=1)
            baths_input = st.number_input("Baths", min_value=0.0, max_value=10.0, value=1.0, step=0.5)
            superhost_input = st.selectbox("Superhost", ["No", "Yes"])
            guest_favourite_input = st.selectbox("Guest Favourite", ["No", "Yes"])

        with col2:
            rating_default = float(train_df["rating"].median()) if train_df["rating"].notna().any() else 4.7
            reviews_default = int(train_df["reviews"].median()) if train_df["reviews"].notna().any() else 20

            loc_df = train_df[train_df["location"] == location_input]
            if len(loc_df) > 0:
                lat_default = float(loc_df["latitude"].median()) if loc_df["latitude"].notna().any() else 40.62
                lon_default = float(loc_df["longitude"].median()) if loc_df["longitude"].notna().any() else 22.95
            else:
                lat_default = 40.62
                lon_default = 22.95

            rating_input = st.number_input("Rating", min_value=0.0, max_value=5.0, value=rating_default, step=0.1)
            reviews_input = st.number_input("Reviews", min_value=0, max_value=5000, value=reviews_default)
            latitude_input = st.number_input("Latitude", value=lat_default, format="%.6f")
            longitude_input = st.number_input("Longitude", value=lon_default, format="%.6f")

        selected_amenities = st.multiselect(
            "Characteristics / Amenities",
            options=sorted(selected_chars),
            default=[]
        )

        submitted = st.form_submit_button("Predict Price")

    if submitted:
        input_dict = {
            "location": location_input,
            "guests": guests_input,
            "bedrooms": bedrooms_input,
            "beds": beds_input,
            "baths": baths_input,
            "rating": rating_input,
            "reviews": reviews_input,
            "latitude": latitude_input,
            "longitude": longitude_input,
            "superhost_num": 1 if superhost_input == "Yes" else 0,
            "guest_favourite_num": 1 if guest_favourite_input == "Yes" else 0,
        }

        for char in selected_chars:
            input_dict[char_col_map[char]] = 1 if char in selected_amenities else 0

        input_df = pd.DataFrame([input_dict])
        predicted_price = pipeline.predict(input_df)[0]

        st.success(f"💰 Εκτιμώμενη τιμή/νύχτα: €{predicted_price:.2f}")

        st.subheader("Input Summary")
        st.dataframe(input_df, use_container_width=True)