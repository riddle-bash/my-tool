import pandas as pd
from collections import defaultdict

USER_GUID = "8799EFF7-E777-4369-B35D-307B7AE273C8"
# -------------------------------------------------------
# Load Excel files
# -------------------------------------------------------
exam_topics = pd.read_excel("./source/examtopics.xlsx")
topic_records = pd.read_excel("./source/topicrecords.xlsx")

start_date = pd.Timestamp("2026-07-08")
end_date = pd.Timestamp("2026-08-22")  # end is exclusive like C#


# -------------------------------------------------------
# TopicUtility.GetTopicScoreRatio
# -------------------------------------------------------
def get_topic_score_ratio(question_count):
    if question_count <= 5:
        return 0.1
    if question_count <= 10:
        return 0.25
    if question_count <= 15:
        return 0.4
    if question_count <= 20:
        return 0.55
    if question_count <= 25:
        return 0.7
    if question_count <= 30:
        return 0.85
    return 1.0


# -------------------------------------------------------
# MergeBoundaries equivalent
# (merge multiple ExamTopic rows into one boundary)
# -------------------------------------------------------
def merge_boundaries(group):
    def nullable_min(series):
        s = series.dropna()
        return None if len(s) == 0 else s.min()

    def nullable_max(series):
        s = series.dropna()
        return None if len(s) == 0 else s.max()

    return {
        "MinVocabLevel": nullable_min(group["MinVocabLevel"]),
        "MaxVocabLevel": nullable_max(group["MaxVocabLevel"]),
        "MinDifficulty": nullable_min(group["MinDifficulty"]),
        "MaxDifficulty": nullable_max(group["MaxDifficulty"]),
        "MinCognitiveLevel": nullable_min(group["MinCognitiveLevel"]),
        "MaxCognitiveLevel": nullable_max(group["MaxCognitiveLevel"]),
        "MinGrade": nullable_min(group["MinGrade"]),
        "MaxGrade": nullable_max(group["MaxGrade"]),
    }


# -------------------------------------------------------
# RecordInBounds
# -------------------------------------------------------
def record_in_bounds(record, bounds):
    def check(value, minv, maxv):
        if pd.isna(value):
            value = 0

        if minv is not None and value != 0 and value < minv:
            return False

        if maxv is not None and value != 0 and value > maxv:
            return False

        return True

    return (
        check(record["QuestionVocabLevel"], bounds["MinVocabLevel"], bounds["MaxVocabLevel"])
        and check(record["Difficulty"], bounds["MinDifficulty"], bounds["MaxDifficulty"])
        and check(record["CognitiveLevel"], bounds["MinCognitiveLevel"], bounds["MaxCognitiveLevel"])
        and check(record["Grade"], bounds["MinGrade"], bounds["MaxGrade"])
    )


# Parse UpdateTime
topic_records["UpdateTime"] = pd.to_datetime(
    topic_records["UpdateTime"],
    utc=True,
    errors="coerce"
)

# -------------------------------------------------------
# Build merged boundaries
# -------------------------------------------------------
boundaries = {}

for (exam_id, topic_id), group in exam_topics.groupby(["ExamId", "TopicId"]):
    boundaries[(exam_id, topic_id)] = merge_boundaries(group)

# -------------------------------------------------------
# Group records by TopicId
# -------------------------------------------------------
records_by_topic = {
    topic: df
    for topic, df in topic_records.groupby("TopicId")
}

# -------------------------------------------------------
# Calculate progress
# -------------------------------------------------------
results = []

for (exam_id, topic_id), bounds in boundaries.items():

    topic_df = records_by_topic.get(topic_id)

    if topic_df is None:
        topic_df = pd.DataFrame(columns=topic_records.columns)

    filtered = topic_df[
        topic_df.apply(lambda r: record_in_bounds(r, bounds), axis=1)
    ]

    correct = int(filtered["CorrectAnswerCount"].sum()) if len(filtered) else 0
    wrong = int(filtered["WrongAnswerCount"].sum()) if len(filtered) else 0
    unanswered = int(filtered["UnansweredCount"].sum()) if len(filtered) else 0
    partial = int(filtered["PartialCorrectCount"].sum()) if len(filtered) else 0

    total_wrong_fraction = (
        float(filtered["TotalWrongAnswerCorrectFraction"].sum())
        if len(filtered)
        else 0.0
    )

    last_update = (
        filtered["UpdateTime"].max()
        if len(filtered)
        else None
    )

    total = correct + wrong + unanswered
    quiz_public_total = correct + wrong

    ratio = get_topic_score_ratio(quiz_public_total)

    score = (
        correct / quiz_public_total * ratio * 100
        if quiz_public_total > 0
        else 0
    )

    results.append({
        "UserGuid": USER_GUID,
        "ExamId": exam_id,
        "TopicId": topic_id,
        "TotalQuestions": total,
        "CorrectQuestions": correct,
        "IncorrectQuestions": wrong,
        "UnansweredQuestions": unanswered,
        "PartialCorrectQuestions": partial,
        "OverallProgressPercentage": score,
        "TotalWrongAnswerCorrectFraction": total_wrong_fraction,
        "LastUpdateTime": last_update,
    })

# -------------------------------------------------------
# Save
# -------------------------------------------------------
result_df = pd.DataFrame(results)

result_df = result_df.sort_values(
    ["ExamId", "TopicId"]
)
result_df["LastUpdateTime"] = (
    pd.to_datetime(result_df["LastUpdateTime"])
    .dt.tz_localize(None)
)

qualified = result_df[
    (result_df["LastUpdateTime"].notna())
    & (result_df["LastUpdateTime"] >= start_date)
    & (result_df["LastUpdateTime"] < end_date)
].copy()

qualified["Link"] = (
    "http://tak12.com/ex/"
    + qualified["ExamId"].astype(str)
    + "/*/luyen-theo-chuyen-de/t/"
    + qualified["TopicId"].astype(str)
    + "/*"
)

qualified = qualified.sort_values(
    ["OverallProgressPercentage", "LastUpdateTime"],
    ascending=[False, False]
)

print(f"Qualified exam-topic pairs: {len(qualified)}")

qualified.to_excel("qualified_topics.xlsx", index=False)

result_df.to_excel("topics_progress.xlsx", index=False)

top10_topics = (
    qualified.sort_values(
        ["OverallProgressPercentage", "LastUpdateTime"],
        ascending=[False, False]
    )
    .groupby("TopicId", as_index=False)
    .first()
    .sort_values("OverallProgressPercentage", ascending=False)
    .head(10)
    .reset_index(drop=True)
)

top10_topics.insert(0, "Index", range(1, len(top10_topics) + 1))

print("\nTop 10 unique topics (best ExamId per TopicId):")
print(
    top10_topics[
        [
            "Index",
            "TopicId",
            "ExamId",
            "OverallProgressPercentage",
            "LastUpdateTime",
            "Link",
        ]
    ].to_string(index=False)
)