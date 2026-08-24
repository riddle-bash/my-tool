WITH ApprovedQuestions AS (
    SELECT q.*
    FROM Questions q
    WHERE q.QuestionType = 1
      AND q.QuestionStatus = 2
      AND q.SubjectId = 2
),
Exam155Topics AS (
    SELECT
        et.TopicId,
        et.ExamId,
        e.ExamName
    FROM ExamTopics et
    INNER JOIN Exams e
        ON e.Id = et.ExamId
    WHERE et.ExamId = 155
        AND et.TopicId = 641
),
TopicExamNames AS (
    SELECT
        et.TopicId,
        STUFF((
            SELECT DISTINCT
                '; ' + et2.ExamName
            FROM Exam155Topics et2
            WHERE et2.TopicId = et.TopicId
            FOR XML PATH(''), TYPE
        ).value('.', 'NVARCHAR(MAX)'), 1, 2, '') AS ExamNames
    FROM Exam155Topics et
    GROUP BY et.TopicId
),
Exam155QuestionMappings AS (
    SELECT DISTINCT
        qt.QuestionId,
        qt.TopicId
    FROM QuestionTopics qt
    INNER JOIN Exam155Topics et
        ON et.TopicId = qt.TopicId
)
SELECT
    ten.ExamNames AS ExamName,
    t.TopicName AS Topic,
    q.Id AS QuestionId,
    q.QuestionText,
    a.Id AS AnswerId,
    a.AnswerText,
    q.FeedbackMessage AS Feedback
FROM ApprovedQuestions q
INNER JOIN Exam155QuestionMappings eqm
    ON eqm.QuestionId = q.Id
INNER JOIN Topics t
    ON t.Id = eqm.TopicId
INNER JOIN TopicExamNames ten
    ON ten.TopicId = eqm.TopicId
LEFT JOIN Answers a
    ON a.QuestionId = q.Id
ORDER BY q.Id, a.Id;