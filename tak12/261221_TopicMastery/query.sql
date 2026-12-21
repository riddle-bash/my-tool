/*
    User topic progress -- SQL form of QuestionRepository.GetMultipleTopicsProgressFromRecords.

    One row per (Exam, Topic) pair, because a topic can belong to several programs and each
    program carries its own bands (Vocab / Difficulty / Cognitive / Grade). The same topic
    therefore scores differently per program; the per-topic mastery number is the best pair
    score, which fetch_user_topic_mastery_list.py builds as a second sheet.

    Rules mirrored from the app:
      - ExamBoundaries: several ExamTopics rows for one pair are combined as a UNION of the
        ranges. Any row leaving a bound open => that bound stays open (NULL); otherwise MIN
        of the mins / MAX of the maxes. (QuestionRepository.MergeBoundaries)
      - ExamBand.RecordDimensionInBounds: no band on a dimension => every record passes;
        band present => records with value 0 (unclassified) are excluded and the value must
        fall inside [Min, Max].
      - TopicUtility.GetTopicScoreRatio: answered <=5 .1, <=10 .25, <=15 .4, <=20 .55,
        <=25 .7, <=30 .85, else 1.
      - OverallProgressPercentage = Correct / (Correct + Wrong) * ratio * 100. Answered
        (= Correct + Wrong) is the "quiz public total" the ratio is read from;
        UnansweredCount feeds TotalQuestions only.
      - ArchivedWrongCount is clamped to WrongAnswerCount, as the app does.

    The /api/tak12/query endpoint runs one read-only batch, so there is no control flow here.
    Edit the DECLARE values below, or let fetch_user_topic_mastery_list.py patch them.
*/

DECLARE @email           NVARCHAR(256)    = N'minhhaivt511@gmail.com';
DECLARE @userGuid        UNIQUEIDENTIFIER = NULL;
DECLARE @examIds         NVARCHAR(MAX)    = NULL;
DECLARE @topicIds        NVARCHAR(MAX)    = NULL;
DECLARE @onlyWithRecords BIT              = 1;

-- @userGuid wins when given; otherwise the account is looked up by email.
DECLARE @targetGuid UNIQUEIDENTIFIER = COALESCE(
    @userGuid,
    (SELECT TOP 1 u.Guid FROM AbpUsers u WHERE u.EmailAddress = @email ORDER BY u.Id)
);

;WITH ParsedExamIds AS (
    SELECT CAST(LTRIM(RTRIM(value)) AS INT) AS value
    FROM STRING_SPLIT(ISNULL(@examIds, N''), ',')
    WHERE LTRIM(RTRIM(value)) <> ''
),
ParsedTopicIds AS (
    SELECT CAST(LTRIM(RTRIM(value)) AS INT) AS value
    FROM STRING_SPLIT(ISNULL(@topicIds, N''), ',')
    WHERE LTRIM(RTRIM(value)) <> ''
),
/*
    Bands per (ExamId, TopicId). COUNT(col) skips NULLs, so COUNT(*) > COUNT(col) is exactly
    "at least one row left this bound open" -> the combined bound is open.
*/
PairBounds AS (
    SELECT
        et.ExamId,
        et.TopicId,
        MAX(et.Importance) AS Importance,
        MIN(et.Name)       AS ExamTopicName,
        CASE WHEN COUNT(*) > COUNT(et.MinVocabLevel)     THEN NULL ELSE MIN(et.MinVocabLevel)     END AS MinVocabLevel,
        CASE WHEN COUNT(*) > COUNT(et.MaxVocabLevel)     THEN NULL ELSE MAX(et.MaxVocabLevel)     END AS MaxVocabLevel,
        CASE WHEN COUNT(*) > COUNT(et.MinDifficulty)     THEN NULL ELSE MIN(et.MinDifficulty)     END AS MinDifficulty,
        CASE WHEN COUNT(*) > COUNT(et.MaxDifficulty)     THEN NULL ELSE MAX(et.MaxDifficulty)     END AS MaxDifficulty,
        CASE WHEN COUNT(*) > COUNT(et.MinCognitiveLevel) THEN NULL ELSE MIN(et.MinCognitiveLevel) END AS MinCognitiveLevel,
        CASE WHEN COUNT(*) > COUNT(et.MaxCognitiveLevel) THEN NULL ELSE MAX(et.MaxCognitiveLevel) END AS MaxCognitiveLevel,
        CASE WHEN COUNT(*) > COUNT(et.MinGrade)          THEN NULL ELSE MIN(et.MinGrade)          END AS MinGrade,
        CASE WHEN COUNT(*) > COUNT(et.MaxGrade)          THEN NULL ELSE MAX(et.MaxGrade)          END AS MaxGrade
    FROM ExamTopics et
    WHERE (NOT EXISTS (SELECT 1 FROM ParsedExamIds)  OR et.ExamId  IN (SELECT value FROM ParsedExamIds))
      AND (NOT EXISTS (SELECT 1 FROM ParsedTopicIds) OR et.TopicId IN (SELECT value FROM ParsedTopicIds))
    GROUP BY et.ExamId, et.TopicId
),
/*
    Records of this user that fall inside the pair's bands. LEFT JOIN so a topic the user has
    never touched still reports 0 -- kept or dropped by @onlyWithRecords further down.
*/
PairTotals AS (
    SELECT
        b.ExamId,
        b.TopicId,
        b.Importance,
        b.ExamTopicName,
        COUNT(r.Id)                                                     AS BandRecordCount,
        ISNULL(SUM(r.CorrectAnswerCount), 0)                            AS CorrectQuestions,
        ISNULL(SUM(r.WrongAnswerCount), 0)                              AS IncorrectQuestions,
        ISNULL(SUM(r.UnansweredCount), 0)                               AS UnansweredQuestions,
        ISNULL(SUM(r.PartialCorrectCount), 0)                           AS PartialCorrectQuestions,
        ISNULL(SUM(r.ArchivedWrongCount), 0)                            AS ArchivedWrongRaw,
        ISNULL(SUM(CAST(r.TotalWrongAnswerCorrectFraction AS FLOAT)), 0) AS TotalWrongAnswerCorrectFraction,
        MAX(r.UpdateTime)                                               AS LastUpdateTime
    FROM PairBounds b
    LEFT JOIN UserTopicRecords r
           ON r.TopicId = b.TopicId
          AND r.CustomerGuid = @targetGuid
          AND ((b.MinVocabLevel IS NULL AND b.MaxVocabLevel IS NULL)
               OR (r.QuestionVocabLevel <> 0
                   AND (b.MinVocabLevel IS NULL OR r.QuestionVocabLevel >= b.MinVocabLevel)
                   AND (b.MaxVocabLevel IS NULL OR r.QuestionVocabLevel <= b.MaxVocabLevel)))
          AND ((b.MinDifficulty IS NULL AND b.MaxDifficulty IS NULL)
               OR (r.Difficulty <> 0
                   AND (b.MinDifficulty IS NULL OR r.Difficulty >= b.MinDifficulty)
                   AND (b.MaxDifficulty IS NULL OR r.Difficulty <= b.MaxDifficulty)))
          AND ((b.MinCognitiveLevel IS NULL AND b.MaxCognitiveLevel IS NULL)
               OR (r.CognitiveLevel <> 0
                   AND (b.MinCognitiveLevel IS NULL OR r.CognitiveLevel >= b.MinCognitiveLevel)
                   AND (b.MaxCognitiveLevel IS NULL OR r.CognitiveLevel <= b.MaxCognitiveLevel)))
          AND ((b.MinGrade IS NULL AND b.MaxGrade IS NULL)
               OR (r.Grade <> 0
                   AND (b.MinGrade IS NULL OR r.Grade >= b.MinGrade)
                   AND (b.MaxGrade IS NULL OR r.Grade <= b.MaxGrade)))
    GROUP BY b.ExamId, b.TopicId, b.Importance, b.ExamTopicName
),
PairScores AS (
    SELECT
        t.*,
        t.CorrectQuestions + t.IncorrectQuestions                         AS AnsweredQuestions,
        t.CorrectQuestions + t.IncorrectQuestions + t.UnansweredQuestions AS TotalQuestions,
        CASE WHEN t.ArchivedWrongRaw > t.IncorrectQuestions
             THEN t.IncorrectQuestions ELSE t.ArchivedWrongRaw END        AS ArchivedWrongQuestions,
        CASE
            WHEN t.CorrectQuestions + t.IncorrectQuestions <= 5  THEN 0.10
            WHEN t.CorrectQuestions + t.IncorrectQuestions <= 10 THEN 0.25
            WHEN t.CorrectQuestions + t.IncorrectQuestions <= 15 THEN 0.40
            WHEN t.CorrectQuestions + t.IncorrectQuestions <= 20 THEN 0.55
            WHEN t.CorrectQuestions + t.IncorrectQuestions <= 25 THEN 0.70
            WHEN t.CorrectQuestions + t.IncorrectQuestions <= 30 THEN 0.85
            ELSE 1.0
        END                                                               AS ScoreRatio
    FROM PairTotals t
)
SELECT
    @email      AS Email,
    @targetGuid AS UserGuid,
    s.ExamId,
    e.ExamName,
    s.TopicId,
    tp.TopicName,
    tp.EnglishName AS TopicEnglishName,
    s.ExamTopicName,
    tp.SortOrder   AS TopicSortOrder,
    s.Importance,
    s.TotalQuestions,
    s.AnsweredQuestions,
    s.CorrectQuestions,
    s.IncorrectQuestions,
    s.UnansweredQuestions,
    s.PartialCorrectQuestions,
    s.ArchivedWrongQuestions,
    s.IncorrectQuestions - s.ArchivedWrongQuestions AS RedoableWrongQuestions,
    s.BandRecordCount,
    CAST(s.ScoreRatio AS FLOAT) AS ScoreRatio,
    CAST(CASE WHEN s.AnsweredQuestions > 0
              THEN CAST(s.CorrectQuestions AS FLOAT) / s.AnsweredQuestions * 100.0
              ELSE 0 END AS FLOAT) AS AccuracyPercentage,
    CAST(CASE WHEN s.AnsweredQuestions > 0
              THEN CAST(s.CorrectQuestions AS FLOAT) / s.AnsweredQuestions * s.ScoreRatio * 100.0
              ELSE 0 END AS FLOAT) AS OverallProgressPercentage,
    s.TotalWrongAnswerCorrectFraction,
    s.LastUpdateTime
FROM PairScores s
JOIN Topics tp ON tp.Id = s.TopicId
JOIN Exams e   ON e.Id  = s.ExamId
WHERE @onlyWithRecords = 0 OR s.BandRecordCount > 0
ORDER BY OverallProgressPercentage DESC, tp.SortOrder, s.TopicId, s.ExamId;
