# %%
import pandas as pd
from pathlib import Path

# Find cricket files automatically
raw_folder = Path("cricket/raw")

match_file = list(raw_folder.rglob("match_info.parquet"))[0]

# Load match information
matches = pd.read_parquet(match_file)

print("Original cricket matches:", len(matches))

# Select required columns
cricket = matches[
    [
        "match_id",
        "team1",
        "team2",
        "venue",
        "toss_winner",
        "winner",
        "start_date",
        "match_type",
        "gender",
        "team_type"
    ]
].copy()

# Remove duplicate match IDs
cricket = cricket.drop_duplicates(subset=["match_id"])

# Remove matches without team information
cricket = cricket.dropna(subset=["team1", "team2"])

# Standardize team names
cricket["team1"] = cricket["team1"].str.strip()
cricket["team2"] = cricket["team2"].str.strip()

# Convert dates
cricket["start_date"] = pd.to_datetime(
    cricket["start_date"], errors="coerce"
)

# Rename columns to project format
cricket = cricket.rename(
    columns={
        "team1": "team_a",
        "team2": "team_b"
    }
)

# Save initial cleaned match data
output_folder = Path("cricket/processed")
output_folder.mkdir(parents=True, exist_ok=True)

output_file = output_folder / "cricket_matches_initial.csv"

cricket.to_csv(output_file, index=False)

print("\n========== CRICKET INITIAL CLEANING ==========")
print("Cleaned matches:", len(cricket))
print("Duplicates:", cricket["match_id"].duplicated().sum())
print("Missing values:")
print(cricket.isnull().sum())
print("\nSaved file:", output_file)
from pathlib import Path
import pandas as pd

files = list(Path("cricket/raw").rglob("ball_by_ball.parquet"))
df = pd.read_parquet(files[0])

print("\n========== INNINGS SUMMARY ==========")

print("\nInnings values:")
print(df["innings"].value_counts().sort_index())

print("\nSample innings:")
print(
    df[["match_id", "innings", "batting_team",
        "runs_off_bat", "extras", "wicket_type"]].head(10)
)

# Calculate runs and wickets for each innings

ball_files = list(Path("cricket/raw").rglob("ball_by_ball.parquet"))
ball_data = pd.read_parquet(ball_files[0])

# Calculate total runs
ball_data["total_runs"] = (
    ball_data["runs_off_bat"].fillna(0)
    + ball_data["extras"].fillna(0)
)

# Count wickets
ball_data["wicket_count"] = ball_data["wicket_type"].notna().astype(int)

# Group by match, innings and batting team
innings_stats = (
    ball_data.groupby(
        ["match_id", "innings", "batting_team"],
        as_index=False
    )
    .agg(
        total_runs=("total_runs", "sum"),
        total_wickets=("wicket_count", "sum")
    )
)

# Save intermediate output
output_file = Path("cricket/processed/cricket_innings_stats.csv")
innings_stats.to_csv(output_file, index=False)

print("\n========== INNINGS STATISTICS ==========")
print("Total innings records:", len(innings_stats))
print("\nFirst 10 records:")
print(innings_stats.head(10).to_string(index=False))
print("\nSaved file:", output_file)

# Calculate match-level team scores

# Combine multiple innings played by the same team
team_scores = (
    innings_stats.groupby(
        ["match_id", "batting_team"],
        as_index=False
    )
    .agg(
        total_runs=("total_runs", "sum"),
        total_wickets=("total_wickets", "sum")
    )
)

# Merge Team A statistics
match_scores = cricket.merge(
    team_scores,
    left_on=["match_id", "team_a"],
    right_on=["match_id", "batting_team"],
    how="left"
)

match_scores = match_scores.rename(
    columns={
        "total_runs": "team_a_runs",
        "total_wickets": "team_a_wickets"
    }
)

match_scores = match_scores.drop(columns=["batting_team"])

# Merge Team B statistics
match_scores = match_scores.merge(
    team_scores,
    left_on=["match_id", "team_b"],
    right_on=["match_id", "batting_team"],
    how="left"
)

match_scores = match_scores.rename(
    columns={
        "total_runs": "team_b_runs",
        "total_wickets": "team_b_wickets"
    }
)

match_scores = match_scores.drop(columns=["batting_team"])

# Get first innings score
first_innings = innings_stats[
    innings_stats["innings"] == 1
][["match_id", "total_runs"]].rename(
    columns={"total_runs": "first_innings_score"}
)

match_scores = match_scores.merge(
    first_innings,
    on="match_id",
    how="left"
)

# Save intermediate file
output_file = Path("cricket/processed/cricket_match_scores.csv")

match_scores.to_csv(output_file, index=False)

print("\n========== MATCH SCORE SUMMARY ==========")
print("Total matches:", len(match_scores))
print("\nSample match scores:")
print(
    match_scores[
        ["match_id", "team_a", "team_b",
         "team_a_runs", "team_b_runs",
         "team_a_wickets", "team_b_wickets",
         "first_innings_score", "winner"]
    ].head(10).to_string(index=False)
)

print("\nSaved file:", output_file)

# Calculate historical team statistics

# Prepare Team A records
team_a_history = match_scores[
    ["match_id", "start_date", "team_a",
     "team_a_runs", "team_a_wickets", "winner"]
].copy()

team_a_history.columns = [
    "match_id", "date", "team",
    "runs", "wickets", "winner"
]

# Prepare Team B records
team_b_history = match_scores[
    ["match_id", "start_date", "team_b",
     "team_b_runs", "team_b_wickets", "winner"]
].copy()

team_b_history.columns = [
    "match_id", "date", "team",
    "runs", "wickets", "winner"
]

# Combine both teams
team_history = pd.concat(
    [team_a_history, team_b_history],
    ignore_index=True
)

team_history["wins"] = (
    team_history["team"] == team_history["winner"]
).astype(int)

# Calculate daily team statistics
daily_stats = (
    team_history.groupby(["team", "date"], as_index=False)
    .agg(
        matches_played=("match_id", "count"),
        wins=("wins", "sum"),
        runs=("runs", "sum"),
        wickets=("wickets", "sum")
    )
    .sort_values(["team", "date"])
)

# Calculate cumulative statistics BEFORE the current date
for column in ["matches_played", "wins", "runs", "wickets"]:
    daily_stats["previous_" + column] = (
        daily_stats.groupby("team")[column].cumsum()
        - daily_stats[column]
    )

# Calculate historical averages
daily_stats["win_rate"] = (
    daily_stats["previous_wins"]
    / daily_stats["previous_matches_played"].replace(0, pd.NA)
)

daily_stats["avg_runs"] = (
    daily_stats["previous_runs"]
    / daily_stats["previous_matches_played"].replace(0, pd.NA)
)

daily_stats["avg_wickets"] = (
    daily_stats["previous_wickets"]
    / daily_stats["previous_matches_played"].replace(0, pd.NA)
)

# First-ever matches have no historical statistics
daily_stats[
    ["win_rate", "avg_runs", "avg_wickets"]
] = daily_stats[
    ["win_rate", "avg_runs", "avg_wickets"]
].fillna(0)

# Merge historical statistics for Team A
match_scores = match_scores.merge(
    daily_stats[
        ["team", "date", "win_rate", "avg_runs", "avg_wickets"]
    ],
    left_on=["team_a", "start_date"],
    right_on=["team", "date"],
    how="left"
)

match_scores = match_scores.rename(
    columns={
        "win_rate": "team_a_win_rate",
        "avg_runs": "team_a_avg_runs",
        "avg_wickets": "team_a_avg_wickets"
    }
)

match_scores = match_scores.drop(columns=["team", "date"])

# Merge historical statistics for Team B
match_scores = match_scores.merge(
    daily_stats[
        ["team", "date", "win_rate", "avg_runs", "avg_wickets"]
    ],
    left_on=["team_b", "start_date"],
    right_on=["team", "date"],
    how="left"
)

match_scores = match_scores.rename(
    columns={
        "win_rate": "team_b_win_rate",
        "avg_runs": "team_b_avg_runs",
        "avg_wickets": "team_b_avg_wickets"
    }
)

match_scores = match_scores.drop(columns=["team", "date"])

# Save historical team statistics
output_file = Path("cricket/processed/cricket_team_history.csv")
match_scores.to_csv(output_file, index=False)

print("\n========== HISTORICAL TEAM STATISTICS ==========")

print(
    match_scores[
        ["match_id", "team_a", "team_a_win_rate",
         "team_a_avg_runs", "team_b",
         "team_b_win_rate", "team_b_avg_runs"]
    ].head(10).to_string(index=False)
)

print("\nSaved file:", output_file)

# %%
# CELL: Validate historical team statistics

print("\n========== DATA QUALITY CHECK ==========")

print("Total matches:", len(match_scores))

print("\nDuplicate match IDs:")
print(match_scores["match_id"].duplicated().sum())

print("\nMissing values:")
print(match_scores.isnull().sum())

print("\nColumns available:")
print(match_scores.columns.tolist())
# %%
