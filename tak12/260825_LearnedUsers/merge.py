import pandas as pd

attempts = pd.read_excel("result.xlsx")
learned = pd.read_excel("learned_questions.xlsx")

result = attempts.merge(
    learned,
    on="EmailAddress",
    how="left",
)

result.to_excel("learned_students_0807_2108.xlsx", index=False)