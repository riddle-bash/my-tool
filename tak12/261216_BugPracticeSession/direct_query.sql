/*
    Inline form of [dbo].[GetTopicQuestionsForPracticeSession] -- see procedure.sql.

    The /api/tak12/query endpoint only accepts read-only statements, so the stored
    logic is rewritten here as a single SELECT batch:
      - the @parsedXxx table variables become STRING_SPLIT CTEs
      - the #AttemptedQuestions temp table becomes the AttemptedQuestions CTE
      - the @xxxCount = 0 guards become NOT EXISTS (SELECT 1 FROM ParsedXxx)

    NOTE: the endpoint scans the whole text (comments included) for write keywords,
    so keep words like the one for running a stored routine out of this file.

    Edit the DECLARE values below, or let fetch_eligible_question.py patch them.
*/

DECLARE @examId              INT              = 92;
DECLARE @userGuid            UNIQUEIDENTIFIER = 'E7B564C2-EBD7-42E4-8B7D-36E4DDA701C0';
DECLARE @isAdmin             BIT              = 1;
DECLARE @questionStatusTypes NVARCHAR(MAX)    = NULL;
DECLARE @difficulties        NVARCHAR(MAX)    = NULL;
DECLARE @vocabLevels         NVARCHAR(MAX)    = NULL;
DECLARE @cognitiveLevels     NVARCHAR(MAX)    = NULL;
DECLARE @grades              NVARCHAR(MAX)    = NULL;
DECLARE @quizFilterType      INT              = NULL;
DECLARE @topics              NVARCHAR(MAX)    = '414,425,429,428,427';

DECLARE @examWorkspaceId INT = (SELECT WorkspaceId FROM Exams WHERE Id = @examId);

;WITH ParsedQuestionStatusTypes AS (
    SELECT CAST(LTRIM(RTRIM(value)) AS INT) AS value
    FROM STRING_SPLIT(ISNULL(@questionStatusTypes, N''), ',')
    WHERE LTRIM(RTRIM(value)) <> ''
),
ParsedDifficulties AS (
    SELECT CAST(LTRIM(RTRIM(value)) AS INT) AS value
    FROM STRING_SPLIT(ISNULL(@difficulties, N''), ',')
    WHERE LTRIM(RTRIM(value)) <> ''
),
ParsedVocabLevels AS (
    SELECT CAST(LTRIM(RTRIM(value)) AS INT) AS value
    FROM STRING_SPLIT(ISNULL(@vocabLevels, N''), ',')
    WHERE LTRIM(RTRIM(value)) <> ''
),
ParsedCognitiveLevels AS (
    SELECT CAST(LTRIM(RTRIM(value)) AS INT) AS value
    FROM STRING_SPLIT(ISNULL(@cognitiveLevels, N''), ',')
    WHERE LTRIM(RTRIM(value)) <> ''
),
ParsedGrades AS (
    SELECT CAST(LTRIM(RTRIM(value)) AS INT) AS value
    FROM STRING_SPLIT(ISNULL(@grades, N''), ',')
    WHERE LTRIM(RTRIM(value)) <> ''
),
ParsedTopics AS (
    SELECT CAST(LTRIM(RTRIM(value)) AS INT) AS value
    FROM STRING_SPLIT(ISNULL(@topics, N''), ',')
    WHERE LTRIM(RTRIM(value)) <> ''
),
-- #AttemptedQuestions in the stored version: QuestionId is a PRIMARY KEY there,
-- so GROUP BY keeps this CTE at one row per question as well.
AttemptedQuestions AS (
    SELECT
        uls.QuestionId,
        MIN(uls.State) AS State
    FROM dbo.UserLearningQuestionState AS uls
    INNER JOIN Questions q ON uls.QuestionId = q.Id
    WHERE uls.CustomerGuid = @userGuid
        AND q.ShowOnQuizOnly = 0
        AND q.QuestionType <> 8
        AND q.QuestionStatus = 2
        AND (@isAdmin = 1 OR ISNULL(q.HiddenDueToContentError, 0) = 0)
        AND q.WorkspaceId = @examWorkspaceId
        AND EXISTS (
            SELECT 1
            FROM QuestionTopics qt
            INNER JOIN ExamTopics et ON qt.TopicId = et.TopicId AND et.ExamId = @examId
            WHERE qt.QuestionId = q.Id
                AND ((et.MinDifficulty IS NULL AND et.MaxDifficulty IS NULL) OR (q.Difficulty IS NOT NULL AND (et.MinDifficulty IS NULL OR q.Difficulty >= et.MinDifficulty) AND (et.MaxDifficulty IS NULL OR q.Difficulty <= et.MaxDifficulty)))
                AND ((et.MinVocabLevel IS NULL AND et.MaxVocabLevel IS NULL) OR (q.VocabLevel IS NOT NULL AND (et.MinVocabLevel IS NULL OR q.VocabLevel >= et.MinVocabLevel) AND (et.MaxVocabLevel IS NULL OR q.VocabLevel <= et.MaxVocabLevel)))
                AND ((et.MinCognitiveLevel IS NULL AND et.MaxCognitiveLevel IS NULL) OR (q.CognitiveLevel IS NOT NULL AND (et.MinCognitiveLevel IS NULL OR q.CognitiveLevel >= et.MinCognitiveLevel) AND (et.MaxCognitiveLevel IS NULL OR q.CognitiveLevel <= et.MaxCognitiveLevel)))
                AND ((et.MinGrade IS NULL AND et.MaxGrade IS NULL) OR (q.Grade IS NOT NULL AND (et.MinGrade IS NULL OR q.Grade >= et.MinGrade) AND (et.MaxGrade IS NULL OR q.Grade <= et.MaxGrade)))
        )
    GROUP BY uls.QuestionId
)
SELECT
    q.*
FROM
    ExamTopics AS et
INNER JOIN Topics AS t ON et.TopicId = t.Id
INNER JOIN QuestionTopics AS qt ON et.TopicId = qt.TopicId
INNER JOIN Questions AS q ON qt.QuestionId = q.Id
LEFT JOIN AttemptedQuestions AS a ON q.Id = a.QuestionId
WHERE
    et.ExamId = @examId
    AND q.ShowOnQuizOnly = 0
    AND q.QuestionType <> 8
    AND q.QuestionStatus = 2
    AND (@isAdmin = 1 OR ISNULL(q.HiddenDueToContentError, 0) = 0)
    AND q.WorkspaceId = @examWorkspaceId
    AND (
        NOT EXISTS (SELECT 1 FROM ParsedQuestionStatusTypes)
        OR (
            (1 IN (SELECT value FROM ParsedQuestionStatusTypes) AND a.QuestionId IS NULL)
            OR
            (2 IN (SELECT value FROM ParsedQuestionStatusTypes) AND a.QuestionId IS NOT NULL AND a.State = 3)
            OR
            (3 IN (SELECT value FROM ParsedQuestionStatusTypes) AND a.QuestionId IS NOT NULL AND a.State IN (0, 2))
            OR
            (4 IN (SELECT value FROM ParsedQuestionStatusTypes) AND a.QuestionId IS NOT NULL AND a.State = 1)
        )
    )
    AND (
        @quizFilterType IS NULL OR @quizFilterType = 0
        OR (@quizFilterType = 1 AND EXISTS (
            SELECT 1 FROM QuizQuestions AS qq
            INNER JOIN Quizzes AS qz ON qq.QuizId = qz.Id
            INNER JOIN QuizCategories AS qc ON qz.QuizCategoryId = qc.Id
            WHERE qq.QuestionId = q.Id AND qc.ExamId = @examId
        ))
        OR (@quizFilterType = 2 AND NOT EXISTS (
            SELECT 1 FROM QuizQuestions AS qq
            INNER JOIN Quizzes AS qz ON qq.QuizId = qz.Id
            INNER JOIN QuizCategories AS qc ON qz.QuizCategoryId = qc.Id
            WHERE qq.QuestionId = q.Id AND qc.ExamId = @examId
        ))
    )
    AND ((et.MinDifficulty IS NULL AND et.MaxDifficulty IS NULL) OR (q.Difficulty IS NOT NULL AND (et.MinDifficulty IS NULL OR q.Difficulty >= et.MinDifficulty) AND (et.MaxDifficulty IS NULL OR q.Difficulty <= et.MaxDifficulty)))
    AND (NOT EXISTS (SELECT 1 FROM ParsedDifficulties) OR q.Difficulty IN (SELECT value FROM ParsedDifficulties))
    AND ((et.MinVocabLevel IS NULL AND et.MaxVocabLevel IS NULL) OR (q.VocabLevel IS NOT NULL AND (et.MinVocabLevel IS NULL OR q.VocabLevel >= et.MinVocabLevel) AND (et.MaxVocabLevel IS NULL OR q.VocabLevel <= et.MaxVocabLevel)))
    AND (NOT EXISTS (SELECT 1 FROM ParsedVocabLevels) OR q.VocabLevel IN (SELECT value FROM ParsedVocabLevels))
    AND ((et.MinCognitiveLevel IS NULL AND et.MaxCognitiveLevel IS NULL) OR (q.CognitiveLevel IS NOT NULL AND (et.MinCognitiveLevel IS NULL OR q.CognitiveLevel >= et.MinCognitiveLevel) AND (et.MaxCognitiveLevel IS NULL OR q.CognitiveLevel <= et.MaxCognitiveLevel)))
    AND (NOT EXISTS (SELECT 1 FROM ParsedCognitiveLevels) OR q.CognitiveLevel IN (SELECT value FROM ParsedCognitiveLevels))
    AND ((et.MinGrade IS NULL AND et.MaxGrade IS NULL) OR (q.Grade IS NOT NULL AND (et.MinGrade IS NULL OR q.Grade >= et.MinGrade) AND (et.MaxGrade IS NULL OR q.Grade <= et.MaxGrade)))
    AND (NOT EXISTS (SELECT 1 FROM ParsedGrades) OR q.Grade IN (SELECT value FROM ParsedGrades))
    AND (
        NOT EXISTS (SELECT 1 FROM ParsedTopics)
        OR t.Id IN (SELECT value FROM ParsedTopics)
    )
OPTION (RECOMPILE);
