DECLARE @TaxonomyId INT = 528;       -- Required taxonomy filter
DECLARE @QuizCategoryId INT = 816;   -- Required quiz category filter

WITH CategoryQuizzes AS (
    SELECT
        qz.Id AS QuizId,
        qz.QuizName
    FROM Quizzes qz
    WHERE qz.QuizCategoryId = @QuizCategoryId
      AND qz.IsDeleted = 0
),
CategoryQuestionQuizzes AS (
    SELECT DISTINCT
        qq.QuestionId,
        qq.QuizId
    FROM QuizQuestions qq
    INNER JOIN CategoryQuizzes cq
        ON cq.QuizId = qq.QuizId
),
QuizNamesByQuestion AS (
    SELECT
        cqq.QuestionId,
        STUFF((
            SELECT DISTINCT
                '; ' + cq2.QuizName
            FROM CategoryQuestionQuizzes cqq2
            INNER JOIN CategoryQuizzes cq2
                ON cq2.QuizId = cqq2.QuizId
            WHERE cqq2.QuestionId = cqq.QuestionId
            FOR XML PATH(''), TYPE
        ).value('.', 'NVARCHAR(MAX)'), 1, 2, '') AS QuizNames
    FROM CategoryQuestionQuizzes cqq
    GROUP BY cqq.QuestionId
),
ApprovedQuestions AS (
    SELECT q.*
    FROM Questions q
    WHERE q.QuestionStatus = 2
      AND q.QuestionType IN (1, 3)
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
ParentPassages AS (
    SELECT
        q.Id,
        q.QuestionText
    FROM Questions q
    WHERE q.QuestionType = 8
),
QuestionTaxonomyMappingsFiltered AS (
    SELECT DISTINCT
        qtm.QuestionId,
        qtm.QuestionTaxonomyId
    FROM QuestionTaxonomyMappings qtm
    WHERE qtm.QuestionTaxonomyId = @TaxonomyId
)
SELECT
    qn.QuizNames AS ExamName,
    tax.Name AS TaxonomyName,
    tax.Id AS TaxonomyId,

    -- Origin question
    q.Id AS QuestionId,
    q.QuestionType,
    q.QuestionText,

    -- Type 8 parent passage (reading context for the origin question)
    pp.QuestionText AS ParentQuestionText,

    -- Type 3 parent -> child questions
    sq.Id AS SubQuestionId,
    sq.QuestionText AS SubQuestionText,

    -- Type 1 parent -> answers
    a.Id AS AnswerId,
    a.AnswerText,
    a.QuestionId AS AnswerQuestionId,
    a.IsCorrectAnswer AS AnswerIsCorrect,

    q.FeedbackMessage AS Feedback

FROM ApprovedQuestions q

INNER JOIN QuestionTaxonomyMappingsFiltered qtm
    ON qtm.QuestionId = q.Id

INNER JOIN QuestionTaxonomies tax
    ON tax.Id = qtm.QuestionTaxonomyId

INNER JOIN QuizNamesByQuestion qn
    ON qn.QuestionId = q.Id

LEFT JOIN Type3SubQuestions sq
    ON q.QuestionType = 3
   AND sq.ParentQuestionId = q.Id

LEFT JOIN Answers a
    ON q.QuestionType = 1
   AND a.QuestionId = q.Id

LEFT JOIN ParentPassages pp
    ON q.ParentQuestionId > 0
   AND pp.Id = q.ParentQuestionId

ORDER BY
    q.Id,
    sq.Id,
    a.Id;
