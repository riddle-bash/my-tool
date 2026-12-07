BEGIN TRANSACTION;

UPDATE dbo.Exams
SET
    IsLearnButtonDisplayName = QuizButtonDisplayName,
    QuizButtonDisplayName = IsLearnButtonDisplayName
WHERE Id = 116;
UPDATE dbo.Exams
SET
    IsLearnButtonDisplayName = QuizButtonDisplayName,
    QuizButtonDisplayName = IsLearnButtonDisplayName
WHERE Id = 152;
UPDATE dbo.Exams
SET
    IsLearnButtonDisplayName = QuizButtonDisplayName,
    QuizButtonDisplayName = IsLearnButtonDisplayName
WHERE Id = 153;
UPDATE dbo.Exams
SET
    IsLearnButtonDisplayName = QuizButtonDisplayName,
    QuizButtonDisplayName = IsLearnButtonDisplayName
WHERE Id = 159;
UPDATE dbo.Exams
SET
    IsLearnButtonDisplayName = QuizButtonDisplayName,
    QuizButtonDisplayName = IsLearnButtonDisplayName
WHERE Id = 160;
UPDATE dbo.Exams
SET
    IsLearnButtonDisplayName = QuizButtonDisplayName,
    QuizButtonDisplayName = IsLearnButtonDisplayName
WHERE Id = 161;
UPDATE dbo.Exams
SET
    IsLearnButtonDisplayName = QuizButtonDisplayName,
    QuizButtonDisplayName = IsLearnButtonDisplayName
WHERE Id = 162;
UPDATE dbo.Exams
SET
    IsLearnButtonDisplayName = QuizButtonDisplayName,
    QuizButtonDisplayName = IsLearnButtonDisplayName
WHERE Id = 163;
UPDATE dbo.Exams
SET
    IsLearnButtonDisplayName = QuizButtonDisplayName,
    QuizButtonDisplayName = IsLearnButtonDisplayName
WHERE Id = 164;
UPDATE dbo.Exams
SET
    IsLearnButtonDisplayName = QuizButtonDisplayName,
    QuizButtonDisplayName = IsLearnButtonDisplayName
WHERE Id = 112;
UPDATE dbo.Exams
SET
    IsLearnButtonDisplayName = QuizButtonDisplayName,
    QuizButtonDisplayName = IsLearnButtonDisplayName
WHERE Id = 8;
UPDATE dbo.Exams
SET
    IsLearnButtonDisplayName = QuizButtonDisplayName,
    QuizButtonDisplayName = IsLearnButtonDisplayName
WHERE Id = 208;
UPDATE dbo.Exams
SET
    IsLearnButtonDisplayName = QuizButtonDisplayName,
    QuizButtonDisplayName = IsLearnButtonDisplayName
WHERE Id = 87;
UPDATE dbo.Exams
SET
    IsLearnButtonDisplayName = QuizButtonDisplayName,
    QuizButtonDisplayName = IsLearnButtonDisplayName
WHERE Id = 86;
UPDATE dbo.Exams
SET
    IsLearnButtonDisplayName = QuizButtonDisplayName,
    QuizButtonDisplayName = IsLearnButtonDisplayName
WHERE Id = 85;
UPDATE dbo.Exams
SET
    IsLearnButtonDisplayName = QuizButtonDisplayName,
    QuizButtonDisplayName = IsLearnButtonDisplayName
WHERE Id = 89;
UPDATE dbo.Exams
SET
    IsLearnButtonDisplayName = QuizButtonDisplayName,
    QuizButtonDisplayName = IsLearnButtonDisplayName
WHERE Id = 90;
UPDATE dbo.Exams
SET
    IsLearnButtonDisplayName = QuizButtonDisplayName,
    QuizButtonDisplayName = IsLearnButtonDisplayName
WHERE Id = 91;
UPDATE dbo.Exams
SET
    IsLearnButtonDisplayName = QuizButtonDisplayName,
    QuizButtonDisplayName = IsLearnButtonDisplayName
WHERE Id = 92;
UPDATE dbo.Exams
SET
    IsLearnButtonDisplayName = QuizButtonDisplayName,
    QuizButtonDisplayName = IsLearnButtonDisplayName
WHERE Id = 182;
UPDATE dbo.Exams
SET
    IsLearnButtonDisplayName = QuizButtonDisplayName,
    QuizButtonDisplayName = IsLearnButtonDisplayName
WHERE Id = 181;
UPDATE dbo.Exams
SET
    IsLearnButtonDisplayName = QuizButtonDisplayName,
    QuizButtonDisplayName = IsLearnButtonDisplayName
WHERE Id = 210;
UPDATE dbo.Exams
SET
    IsLearnButtonDisplayName = QuizButtonDisplayName,
    QuizButtonDisplayName = IsLearnButtonDisplayName
WHERE Id = 184;
UPDATE dbo.Exams
SET
    IsLearnButtonDisplayName = QuizButtonDisplayName,
    QuizButtonDisplayName = IsLearnButtonDisplayName
WHERE Id = 176;
UPDATE dbo.Exams
SET
    IsLearnButtonDisplayName = QuizButtonDisplayName,
    QuizButtonDisplayName = IsLearnButtonDisplayName
WHERE Id = 170;
UPDATE dbo.Exams
SET
    IsLearnButtonDisplayName = QuizButtonDisplayName,
    QuizButtonDisplayName = IsLearnButtonDisplayName
WHERE Id = 174;
UPDATE dbo.Exams
SET
    IsLearnButtonDisplayName = QuizButtonDisplayName,
    QuizButtonDisplayName = IsLearnButtonDisplayName
WHERE Id = 177;
UPDATE dbo.Exams
SET
    IsLearnButtonDisplayName = QuizButtonDisplayName,
    QuizButtonDisplayName = IsLearnButtonDisplayName
WHERE Id = 180;
UPDATE dbo.Exams
SET
    IsLearnButtonDisplayName = QuizButtonDisplayName,
    QuizButtonDisplayName = IsLearnButtonDisplayName
WHERE Id = 178;
UPDATE dbo.Exams
SET
    IsLearnButtonDisplayName = QuizButtonDisplayName,
    QuizButtonDisplayName = IsLearnButtonDisplayName
WHERE Id = 209;

-- Verify before committing
SELECT Id, ExamName, IsLearnButtonDisplayName, QuizButtonDisplayName
FROM dbo.Exams
WHERE Id IN (116, 152, 153, 159, 160, 161, 162, 163, 164, 112, 8, 208, 87, 86, 85, 89, 90, 91, 92, 182, 181, 210, 184, 176, 170, 174, 177, 180, 178, 209);

-- COMMIT TRANSACTION;
-- ROLLBACK TRANSACTION;