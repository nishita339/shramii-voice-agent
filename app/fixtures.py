"""Fictional bookings. A row represents one simulated call, never a phone number."""
SLOTS = ["09:00", "11:00", "14:00", "16:00"]
TECHS = ["Asha", "Kabir", "Meera"]
NAMES = ["Ira", "Vikram", "Rani", "Sam", "Neha", "Raj", "Aman", "Tara", "Avi", "Zoya",
         "Dev", "Mina", "Noor", "Jay"]
IDS = [f"V{i:02}" for i in range(1, 11)] + [f"W{i}" for i in range(1, 5)]
CUSTOMERS = dict(zip(IDS, NAMES))
BOOKED = {v: [TECHS[i % 3], SLOTS[i // 3]] for i, v in enumerate(IDS[:10])}
# FIFO, already opted in for that exact window and ready to receive a technician.
WAIT = {"W1": "11:00", "W2": "14:00", "W3": "11:00", "W4": "09:00"}
CALLS = [
    ("1", "AC is leaking, near City Park, 9 am", ""),
    ("1", "फ्रिज ठंडा नहीं करता, मंदिर के पास, सुबह 9 बजे", ""),
    ("1", "Washer is noisy, by Green School, 09:00", ""),
    ("2", "", ""),
    ("3", "Cooler leaks, near Lake Gate, 4 pm", ""),
    ("1", "Burning smell from washer, near Mall, 11 am", ""),
    ("1", "Oven not heating, near Library, 2 pm", "What is the inspection fee?"),
    ("1", "पंखा बंद है, बाजार के पास, दोपहर 2 बजे", ""),
    (None, "", ""),
    ("1", "AC not cooling, near Town Hall, 4 pm", "")
]
CASES = [
    ("Wrong key", "7", "", "", "invalid_key"),
    ("No answer", None, "", "", "no_answer"),
    ("Changed mind", "1", "Actually, I will not be home", "", "unavailable"),
    ("Vague time", "1", "Come sometime after lunch, maybe", "", "unclear"),
    ("Full slot", "3", "AC leaks, near Clock Tower, 9 am", "", "slot_full"),
    ("Urgent", "1", "There is a burning smell from the appliance", "", "urgent"),
    ("Unknown price", "1", "", "How much will the repair cost?", "unknown_faq"),
    ("Opt out", "1", "Do not call me again", "", "opt_out"),
]
