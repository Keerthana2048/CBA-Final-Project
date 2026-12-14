
import pandas as pd
import joblib

from sklearn.model_selection import train_test_split
from sklearn.ensemble import RandomForestClassifier
from sklearn.preprocessing import LabelEncoder
from sklearn.metrics import accuracy_score

# Dataset location
DATA_PATH = r"C:\Users\funny\Downloads\cricket_dataset\match_info.csv"

# Load dataset
df = pd.read_csv(DATA_PATH)

print("Cricket dataset loaded:", df.shape)

# Select required columns
df = df[
    [
        "team1",
        "team2",
        "toss_winner",
        "toss_decision",
        "match_type",
        "winner"
    ]
].copy()

# Remove missing values
df = df.dropna()

# Keep only valid match winners
df = df[
    (df["winner"] == df["team1"]) |
    (df["winner"] == df["team2"])
].copy()

# Remove winner classes with fewer than 2 matches
winner_counts = df["winner"].value_counts()
valid_winners = winner_counts[winner_counts >= 2].index
df = df[df["winner"].isin(valid_winners)].copy()

print("Usable matches:", len(df))

# Encode input columns
encoders = {}

for column in [
    "team1",
    "team2",
    "toss_winner",
    "toss_decision",
    "match_type"
]:
    encoder = LabelEncoder()
    df[column] = encoder.fit_transform(df[column].astype(str))
    encoders[column] = encoder

# Features
X = df[
    [
        "team1",
        "team2",
        "toss_winner",
        "toss_decision",
        "match_type"
    ]
]

# Target
y = df["winner"]

winner_encoder = LabelEncoder()
y = winner_encoder.fit_transform(y)

# Split dataset
X_train, X_test, y_train, y_test = train_test_split(
    X,
    y,
    test_size=0.2,
    random_state=42,
    stratify=y
)

print("Training cricket model...")

# Create model
model = RandomForestClassifier(
    n_estimators=100,
    random_state=42,
    class_weight="balanced",
    n_jobs=-1
)

# Train
model.fit(X_train, y_train)

# Predict
predictions = model.predict(X_test)

# Accuracy
accuracy = accuracy_score(y_test, predictions)

print("\nCricket Winner Prediction Model")
print("Accuracy:", round(accuracy * 100, 2), "%")

# Save model files
joblib.dump(model, "cricket_winner_model.pkl")
joblib.dump(encoders, "cricket_encoders.pkl")
joblib.dump(winner_encoder, "cricket_winner_encoder.pkl")

print("\nCricket model saved successfully!")
