
import pandas as pd
import pickle
from pathlib import Path

from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.naive_bayes import MultinomialNB
from sklearn.pipeline import Pipeline
from sklearn.model_selection import train_test_split
from sklearn.metrics import (
    accuracy_score,
    classification_report,
    confusion_matrix
)

# Get the folder where this Python file is saved
BASE_DIR = Path(__file__).resolve().parent

DATASET_PATH = BASE_DIR / "dataset.csv"
MODEL_PATH = BASE_DIR / "docsort_model.pkl"


def train_model():

    print("\n========== DocSort AI Training ==========\n")

    # Load training dataset
    data = pd.read_csv(DATASET_PATH)

    # Clean dataset
    data = data.dropna(subset=["text", "category"])
    data["text"] = data["text"].astype(str).str.strip()
    data["category"] = data["category"].astype(str).str.strip()
    data = data[data["text"] != ""]

    X = data["text"]
    y = data["category"]

    print("Total examples:", len(data))

    print("\nCategory distribution:")
    print(y.value_counts())

    # Split dataset for evaluation
    X_train, X_test, y_train, y_test = train_test_split(
        X,
        y,
        test_size=0.20,
        random_state=42,
        stratify=y
    )

    # Create machine learning pipeline
    model = Pipeline([
        ("tfidf", TfidfVectorizer(
            lowercase=True,
            ngram_range=(1, 2),
            sublinear_tf=True
        )),
        ("classifier", MultinomialNB(alpha=0.5))
    ])

    # Train and evaluate
    print("\nTraining model...")

    model.fit(X_train, y_train)

    predictions = model.predict(X_test)

    accuracy = accuracy_score(y_test, predictions)

    print("\n========== MODEL EVALUATION ==========")

    print(f"\nAccuracy: {accuracy * 100:.2f}%")

    print("\nClassification Report:")
    print(classification_report(
        y_test,
        predictions,
        zero_division=0
    ))

    print("\nConfusion Matrix:")
    print(confusion_matrix(y_test, predictions))

    # Train final model using complete dataset
    print("\nTraining final model on complete dataset...")

    model.fit(X, y)

    # Save model
    with open(MODEL_PATH, "wb") as file:
        pickle.dump(model, file)

    print("\n========== TRAINING COMPLETED ==========")
    print("Model saved successfully!")
    print("Model location:", MODEL_PATH)
    print("Categories:", model.classes_)


if __name__ == "__main__":
    train_model()
