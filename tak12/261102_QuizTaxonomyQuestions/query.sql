
DECLARE @TaxonomyId INT = 528; -- Required taxonomy filter

WITH QuizQuestionsFiltered AS (
    SELECT DISTINCT
        qq.QuestionId,
        qq.QuizId
    FROM QuizQuestions qq
    WHERE qq.QuizId IN (12348, 14022) -- Quiz IDs, ngăn cách bằng dấu phẩy
),
QuizNamesByQuestion AS (
    SELECT
        qqf.QuestionId,
        qz.QuizName AS QuizName
    FROM QuizQuestionsFiltered qqf
    INNER JOIN Quizzes qz
        ON qz.Id = qqf.QuizId
       AND qz.IsDeleted = 0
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
    qn.QuizName AS ExamName,
    tax.Name AS TaxonomyName,
    tax.Id AS TaxonomyId,

    -- Origin question
    q.Id AS QuestionId,
    q.QuestionType,
    q.QuestionText,

    -- Type 8 parent passage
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

INNER JOIN QuizQuestionsFiltered qqf
    ON qqf.QuestionId = q.Id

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
