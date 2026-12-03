import joblib
import pandas as pd

# Load trained model
model = joblib.load("osteoarthritis_model.pkl")


def predict_osteoarthritis(data):

    columns = [
        "age",
        "gender",
        "bmi",
        "knee_pain",
        "stiffness",
        "swelling",
        "walking_difficulty",
        "stairs_difficulty",
        "previous_injury",
        "physical_activity",
        "family_history"
    ]

    # Create DataFrame
    input_data = pd.DataFrame([data], columns=columns)

    # Predict
    prediction = model.predict(input_data)[0]

    # Convert prediction to result
    if prediction == 0:
        result = "Low Risk"
    elif prediction == 1:
        result = "Moderate Risk"
    else:
        result = "High Risk"

    return result