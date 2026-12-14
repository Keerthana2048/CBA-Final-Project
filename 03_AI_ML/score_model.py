
import pandas as pd
import joblib

from sklearn.model_selection import train_test_split
from sklearn.ensemble import RandomForestRegressor
from sklearn.preprocessing import LabelEncoder
from sklearn.metrics import mean_absolute_error, r2_score

CRICKET_PATH = r"C:\Users\funny\Downloads\cricket_dataset\ball_by_ball_ipl.csv"

FOOTBALL_PATH = r"C:\Users\funny\Downloads\football-data-master\football-data-master\data\results\games.parquet"

print("Loading datasets...")

# ==================================================
# 1. CRICKET SCORE PREDICTION MODEL
# ==================================================

print("\nPreparing cricket dataset...")

cricket = pd.read_csv(CRICKET_PATH, low_memory=False)

cricket["runs_off_bat"] = pd.to_numeric(
    cricket["runs_off_bat"], errors="coerce"
).fillna(0)

cricket["extras"] = pd.to_numeric(
    cricket["extras"], errors="coerce"
).fillna(0)

cricket["total_runs"] = (
    cricket["runs_off_bat"] + cricket["extras"]
)

cricket["season"] = (
    cricket["season"]
    .astype(str)
    .str.extract(r"(\d{4})")[0]
)

cricket["season"] = pd.to_numeric(
    cricket["season"], errors="coerce"
)

innings = cricket.groupby(
    ["match_id", "innings", "batting_team", "bowling_team", "season"],
    dropna=True
).agg(
    total_score=("total_runs", "sum"),
    total_wickets=("player_dismissed", "count"),
    total_balls=("actual_delivery", "count")
).reset_index()

innings = innings.dropna()
innings = innings[innings["total_score"] > 0]

# Encode team names
cricket_team_encoder = LabelEncoder()

all_teams = pd.concat([
    innings["batting_team"],
    innings["bowling_team"]
])

cricket_team_encoder.fit(all_teams)

innings["batting_team_id"] = (
    cricket_team_encoder.transform(innings["batting_team"])
)

innings["bowling_team_id"] = (
    cricket_team_encoder.transform(innings["bowling_team"])
)

X_cricket = innings[
    ["innings", "season", "batting_team_id", "bowling_team_id"]
].copy()

X_cricket["innings"] = pd.to_numeric(
    X_cricket["innings"], errors="coerce"
)

X_cricket["season"] = pd.to_numeric(
    X_cricket["season"], errors="coerce"
)

y_cricket = innings["total_score"]

valid = X_cricket.notna().all(axis=1) & y_cricket.notna()

X_cricket = X_cricket.loc[valid]
y_cricket = y_cricket.loc[valid]

print("Cricket innings records:", len(X_cricket))
print("Training smaller cricket score model...")

X_train, X_test, y_train, y_test = train_test_split(
    X_cricket,
    y_cricket,
    test_size=0.2,
    random_state=42
)

cricket_score_model = RandomForestRegressor(
    n_estimators=30,
    max_depth=15,
    min_samples_leaf=5,
    random_state=42,
    n_jobs=-1
)

cricket_score_model.fit(X_train, y_train)

predictions = cricket_score_model.predict(X_test)

print("\nCricket Score Prediction Results")
print("MAE:", round(mean_absolute_error(y_test, predictions), 2))
print("R2 Score:", round(r2_score(y_test, predictions), 3))

joblib.dump(
    cricket_score_model,
    "cricket_score_model.pkl",
    compress=3
)

joblib.dump(
    cricket_team_encoder,
    "cricket_score_encoder.pkl"
)

print("Cricket score model saved successfully!")


# ==================================================
# 2. FOOTBALL GOALS PREDICTION MODEL
# ==================================================

print("\nPreparing football dataset...")

football = pd.read_parquet(FOOTBALL_PATH)

football = football[
    ["home", "away", "gh", "ga"]
].dropna().copy()

football["gh"] = pd.to_numeric(
    football["gh"], errors="coerce"
)

football["ga"] = pd.to_numeric(
    football["ga"], errors="coerce"
)

football = football.dropna()

# Fit encoder before sampling so all known teams are retained
football_team_encoder = LabelEncoder()

all_football_teams = pd.concat([
    football["home"],
    football["away"]
])

football_team_encoder.fit(all_football_teams)

# Use a smaller dataset
football = football.sample(
    n=min(150000, len(football)),
    random_state=42
).reset_index(drop=True)

print("Football matches used:", len(football))

football["home_id"] = (
    football_team_encoder.transform(football["home"])
)

football["away_id"] = (
    football_team_encoder.transform(football["away"])
)

X_football = football[
    ["home_id", "away_id"]
]

y_football = football["gh"] + football["ga"]

X_train, X_test, y_train, y_test = train_test_split(
    X_football,
    y_football,
    test_size=0.2,
    random_state=42
)

print("Training smaller football goals model...")

football_score_model = RandomForestRegressor(
    n_estimators=30,
    max_depth=15,
    min_samples_leaf=5,
    random_state=42,
    n_jobs=-1
)

football_score_model.fit(X_train, y_train)

predictions = football_score_model.predict(X_test)

print("\nFootball Goals Prediction Results")
print("MAE:", round(mean_absolute_error(y_test, predictions), 2))
print("R2 Score:", round(r2_score(y_test, predictions), 3))

joblib.dump(
    football_score_model,
    "football_goals_model.pkl",
    compress=3
)

joblib.dump(
    football_team_encoder,
    "football_score_encoder.pkl"
)

print("\nBoth smaller score prediction models saved successfully!")
