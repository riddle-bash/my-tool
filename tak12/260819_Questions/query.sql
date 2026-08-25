WITH ApprovedQuestions AS (
    SELECT q.*
    FROM Questions q
    WHERE q.QuestionStatus = 2
      AND q.QuestionType IN (1, 3)
      AND q.Id = 160975
),
Type3SubQuestions AS (
    SELECT
        q.Id,
        q.ParentQuestionId,
        q.QuestionText
    FROM Questions q
    WHERE q.QuestionType = 1
      AND q.ParentQuestionId > 0
),
Exam155Topics AS (
    SELECT
        et.TopicId,
        et.ExamId,
        e.ExamName
    FROM ExamTopics et
    INNER JOIN Exams e
        ON e.Id = et.ExamId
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
    WHERE et.ExamId = 155
        -- AND et.TopicId = 641
)
SELECT
    ten.ExamNames AS ExamName,
    t.TopicName AS Topic,

    -- Parent question
    q.Id AS QuestionId,
    q.QuestionType,
    q.QuestionText,

    -- For Type 3, this is the child/sub-question
    sq.Id AS SubQuestionId,
    sq.QuestionText AS SubQuestionText,

    -- For Type 1, these contain the answers
    a.Id AS AnswerId,
    a.AnswerText,
    a.QuestionId AS AnswerQuestionId,
    a.IsCorrectAnswer AS AnswerIsCorrect,

    q.FeedbackMessage AS Feedback

FROM ApprovedQuestions q

INNER JOIN Exam155QuestionMappings eqm
    ON eqm.QuestionId = q.Id

INNER JOIN Topics t
    ON t.Id = eqm.TopicId

INNER JOIN TopicExamNames ten
    ON ten.TopicId = eqm.TopicId

-- Type 3 parent -> child questions
LEFT JOIN Type3SubQuestions sq
    ON q.QuestionType = 3
   AND sq.ParentQuestionId = q.Id

-- Type 1 parent -> answers
LEFT JOIN Answers a
    ON q.QuestionType = 1
   AND a.QuestionId = q.Id

ORDER BY
    q.Id,
    sq.Id,
    a.Id;