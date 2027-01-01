
-- ===== 2. Picker + build phiên ôn =====
CREATE PROCEDURE [dbo].[GetTopicQuestionsForPracticeSession]
    @examId INT,
    @userGuid UNIQUEIDENTIFIER,
    @isAdmin BIT,
    @questionStatusTypes NVARCHAR(MAX) = NULL,
    @difficulties NVARCHAR(MAX) = NULL,
    @vocabLevels NVARCHAR(MAX) = NULL,
    @cognitiveLevels NVARCHAR(MAX) = NULL,
    @grades NVARCHAR(MAX) = NULL,
    @quizFilterType INT = NULL,
    @topics NVARCHAR(MAX) = NULL
AS
BEGIN
    SET NOCOUNT ON;

    DECLARE @examWorkspaceId INT;
    SELECT @examWorkspaceId = WorkspaceId FROM Exams WHERE Id = @examId;

    CREATE TABLE #AttemptedQuestions (
        QuestionId INT PRIMARY KEY,
        State TINYINT NOT NULL
    );

    DECLARE @parsedQuestionStatusTypes TABLE (value INT);
    DECLARE @parsedDifficulties TABLE (value INT);
    DECLARE @parsedVocabLevels TABLE (value INT);
    DECLARE @parsedCognitiveLevels TABLE (value INT);
    DECLARE @parsedGrades TABLE (value INT);
    DECLARE @parsedTopics TABLE (value INT);

    DECLARE @questionStatusTypesCount INT = 0;
    IF @questionStatusTypes IS NOT NULL AND LTRIM(RTRIM(@questionStatusTypes)) <> ''
    BEGIN
        INSERT INTO @parsedQuestionStatusTypes
        SELECT CAST(LTRIM(RTRIM(value)) AS INT)
        FROM STRING_SPLIT(@questionStatusTypes, ',')
        WHERE LTRIM(RTRIM(value)) <> '';
        SET @questionStatusTypesCount = @@ROWCOUNT;
    END

    DECLARE @difficultiesCount INT = 0;
    IF @difficulties IS NOT NULL AND LTRIM(RTRIM(@difficulties)) <> ''
    BEGIN
        INSERT INTO @parsedDifficulties
        SELECT CAST(LTRIM(RTRIM(value)) AS INT)
        FROM STRING_SPLIT(@difficulties, ',')
        WHERE LTRIM(RTRIM(value)) <> '';
        SET @difficultiesCount = @@ROWCOUNT;
    END

    DECLARE @vocabLevelsCount INT = 0;
    IF @vocabLevels IS NOT NULL AND LTRIM(RTRIM(@vocabLevels)) <> ''
    BEGIN
        INSERT INTO @parsedVocabLevels
        SELECT CAST(LTRIM(RTRIM(value)) AS INT)
        FROM STRING_SPLIT(@vocabLevels, ',')
        WHERE LTRIM(RTRIM(value)) <> '';
        SET @vocabLevelsCount = @@ROWCOUNT;
    END

    DECLARE @cognitiveLevelsCount INT = 0;
    IF @cognitiveLevels IS NOT NULL AND LTRIM(RTRIM(@cognitiveLevels)) <> ''
    BEGIN
        INSERT INTO @parsedCognitiveLevels
        SELECT CAST(LTRIM(RTRIM(value)) AS INT)
        FROM STRING_SPLIT(@cognitiveLevels, ',')
        WHERE LTRIM(RTRIM(value)) <> '';
        SET @cognitiveLevelsCount = @@ROWCOUNT;
    END

    DECLARE @gradesCount INT = 0;
    IF @grades IS NOT NULL AND LTRIM(RTRIM(@grades)) <> ''
    BEGIN
        INSERT INTO @parsedGrades
        SELECT CAST(LTRIM(RTRIM(value)) AS INT)
        FROM STRING_SPLIT(@grades, ',')
        WHERE LTRIM(RTRIM(value)) <> '';
        SET @gradesCount = @@ROWCOUNT;
    END

    DECLARE @topicsCount INT = 0;
    IF @topics IS NOT NULL AND LTRIM(RTRIM(@topics)) <> ''
    BEGIN
        INSERT INTO @parsedTopics
        SELECT CAST(LTRIM(RTRIM(value)) AS INT)
        FROM STRING_SPLIT(@topics, ',')
        WHERE LTRIM(RTRIM(value)) <> '';
        SET @topicsCount = @@ROWCOUNT;
    END

    INSERT INTO #AttemptedQuestions (QuestionId, State)
    SELECT
        uls.QuestionId,
        uls.State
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
        );

    SELECT
        q.*
    FROM
        ExamTopics AS et
    INNER JOIN Topics AS t ON et.TopicId = t.Id
    INNER JOIN QuestionTopics AS qt ON et.TopicId = qt.TopicId
    INNER JOIN Questions AS q ON qt.QuestionId = q.Id
    LEFT JOIN #AttemptedQuestions AS a ON q.Id = a.QuestionId
    WHERE
        et.ExamId = @examId
        AND q.ShowOnQuizOnly = 0
        AND q.QuestionType <> 8
        AND q.QuestionStatus = 2
        AND (@isAdmin = 1 OR ISNULL(q.HiddenDueToContentError, 0) = 0)
        AND q.WorkspaceId = @examWorkspaceId
        AND (
            @questionStatusTypesCount = 0
            OR (
                (1 IN (SELECT value FROM @parsedQuestionStatusTypes) AND a.QuestionId IS NULL)
                OR
                (2 IN (SELECT value FROM @parsedQuestionStatusTypes) AND a.QuestionId IS NOT NULL AND a.State = 3)
                OR
                (3 IN (SELECT value FROM @parsedQuestionStatusTypes) AND a.QuestionId IS NOT NULL AND a.State IN (0, 2))
                OR
                (4 IN (SELECT value FROM @parsedQuestionStatusTypes) AND a.QuestionId IS NOT NULL AND a.State = 1)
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
        AND (@difficultiesCount = 0 OR q.Difficulty IN (SELECT value FROM @parsedDifficulties))
        AND ((et.MinVocabLevel IS NULL AND et.MaxVocabLevel IS NULL) OR (q.VocabLevel IS NOT NULL AND (et.MinVocabLevel IS NULL OR q.VocabLevel >= et.MinVocabLevel) AND (et.MaxVocabLevel IS NULL OR q.VocabLevel <= et.MaxVocabLevel)))
        AND (@vocabLevelsCount = 0 OR q.VocabLevel IN (SELECT value FROM @parsedVocabLevels))
        AND ((et.MinCognitiveLevel IS NULL AND et.MaxCognitiveLevel IS NULL) OR (q.CognitiveLevel IS NOT NULL AND (et.MinCognitiveLevel IS NULL OR q.CognitiveLevel >= et.MinCognitiveLevel) AND (et.MaxCognitiveLevel IS NULL OR q.CognitiveLevel <= et.MaxCognitiveLevel)))
        AND (@cognitiveLevelsCount = 0 OR q.CognitiveLevel IN (SELECT value FROM @parsedCognitiveLevels))
        AND ((et.MinGrade IS NULL AND et.MaxGrade IS NULL) OR (q.Grade IS NOT NULL AND (et.MinGrade IS NULL OR q.Grade >= et.MinGrade) AND (et.MaxGrade IS NULL OR q.Grade <= et.MaxGrade)))
        AND (@gradesCount = 0 OR q.Grade IN (SELECT value FROM @parsedGrades))
        AND (
            (@topicsCount = 0)
            OR (@topicsCount > 0 AND t.Id IN (SELECT value FROM @parsedTopics))
        )
    OPTION (RECOMPILE);

    DROP TABLE #AttemptedQuestions;
END
