
import pandas as pd
from sklearn.model_selection import train_test_split
from sklearn.ensemble import RandomForestClassifier
from sklearn.preprocessing import LabelEncoder
from sklearn.metrics import accuracy_score
import joblib

# Dataset location
DATA_PATH = r"C:\Users\funny\Downloads\football-data-master\football-data-master\data\results\games.parquet"

print("Loading football dataset...")

# Load dataset
df = pd.read_parquet(DATA_PATH)

# Keep required columns
df = df[["home", "away", "gh", "ga"]].dropna()

# Create winner labels
def get_winner(row):
    if row["gh"] > row["ga"]:
        return "Home Win"
    elif row["gh"] < row["ga"]:
        return "Away Win"
    return "Draw"

df["result"] = df.apply(get_winner, axis=1)

# Use a smaller dataset
df = df.sample(
    n=min(150000, len(df)),
    random_state=42
).reset_index(drop=True)

print("Dataset records used:", len(df))

# Convert team names into numbers
encoder = LabelEncoder()
all_teams = pd.concat([df["home"], df["away"]])
encoder.fit(all_teams)

df["home_id"] = encoder.transform(df["home"])
df["away_id"] = encoder.transform(df["away"])

# Features and target
X = df[["home_id", "away_id"]]
y = df["result"]

# Split dataset
X_train, X_test, y_train, y_test = train_test_split(
    X,
    y,
    test_size=0.2,
    random_state=42,
    stratify=y
)

print("Training smaller football model...")

# Train smaller Random Forest
model = RandomForestClassifier(
    n_estimators=30,
    max_depth=15,
    min_samples_leaf=5,
    random_state=42,
    n_jobs=-1
)

model.fit(X_train, y_train)

# Evaluate model
predictions = model.predict(X_test)
accuracy = accuracy_score(y_test, predictions)

print("\nFootball Winner Prediction Model")
print("Accuracy:", round(accuracy * 100, 2), "%")

# Save model
joblib.dump(model, "football_winner_model.pkl", compress=3)
joblib.dump(encoder, "football_team_encoder.pkl")

print("\nSmaller Football model saved successfully!")
