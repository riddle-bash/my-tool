DECLARE @TaxonomyId INT = 528; -- Optional taxonomy filter
DECLARE @ExamId INT = 181;    -- Optional exam filter (NULL = all exams)

WITH ApprovedQuestions AS (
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
ExamTaxonomyMappings AS (
    SELECT DISTINCT
        eqt.QuestionTaxonomyId,
        eqt.ExamId,
        e.ExamName
    FROM ExamQuestionTaxonomies eqt
    INNER JOIN Exams e
        ON e.Id = eqt.ExamId
    WHERE @ExamId IS NULL
       OR eqt.ExamId = @ExamId
),
TaxonomyExamNames AS (
    SELECT
        etm.QuestionTaxonomyId,
        STUFF((
            SELECT DISTINCT
                '; ' + etm2.ExamName
            FROM ExamTaxonomyMappings etm2
            WHERE etm2.QuestionTaxonomyId = etm.QuestionTaxonomyId
            FOR XML PATH(''), TYPE
        ).value('.', 'NVARCHAR(MAX)'), 1, 2, '') AS ExamNames
    FROM ExamTaxonomyMappings etm
    GROUP BY etm.QuestionTaxonomyId
),
QuestionTaxonomyMappingsFiltered AS (
    SELECT DISTINCT
        qtm.QuestionId,
        qtm.QuestionTaxonomyId
    FROM QuestionTaxonomyMappings qtm
    WHERE @TaxonomyId IS NULL
       OR qtm.QuestionTaxonomyId = @TaxonomyId
)
SELECT
    ten.ExamNames AS ExamName,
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

INNER JOIN TaxonomyExamNames ten
    ON ten.QuestionTaxonomyId = qtm.QuestionTaxonomyId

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