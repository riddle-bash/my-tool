DECLARE @StartDate DATE = '2026-07-01';
DEClARE @Keyword NVARCHAR(MAX) = N'%vào 6%';

;WITH ActiveExams AS (
    SELECT ExamId
    FROM dbo.Menus
    WHERE ExamId IS NOT NULL
),
TargetExams AS (
    SELECT Id, ExamName
    FROM dbo.Exams
    WHERE ExamName LIKE @Keyword
    AND Id IN (SELECT ExamId FROM ActiveExams)
),
InterestedUsers AS (
    SELECT DISTINCT
        u.Id AS UserId,
        u.EmailAddress,
        u.PhoneNumber
    FROM dbo.AbpUsers u
    INNER JOIN dbo.UserExamRecords uer
        ON uer.CustomerGuid = u.Guid
    INNER JOIN TargetExams te
        ON te.Id = uer.ExamId
    WHERE u.IsDeleted = 0
),
ActiveUsers AS (
    SELECT DISTINCT
        uer.CustomerGuid
    FROM dbo.UserExamRecords uer
    WHERE uer.DataDate >= @StartDate
      AND uer.ExamId IN (SELECT Id FROM TargetExams)
),
QualifiedUsers AS (
    SELECT iu.UserId, iu.EmailAddress, iu.PhoneNumber
    FROM InterestedUsers iu
    INNER JOIN dbo.AbpUsers u
        ON u.Id = iu.UserId
    INNER JOIN ActiveUsers au
        ON au.CustomerGuid = u.Guid
),
InterestedExamNames AS (
    SELECT
        qu.UserId,
        STUFF((
            SELECT N'; ' + CAST(ae.ExamName AS NVARCHAR(MAX))
            FROM dbo.Exams ae
            WHERE EXISTS (
                SELECT 1
                FROM dbo.UserExamRecords uer
                INNER JOIN dbo.AbpUsers u
                    ON u.Guid = uer.CustomerGuid
                WHERE u.Id = qu.UserId
                  AND uer.ExamId = ae.Id
            )
            ORDER BY ae.ExamName
            FOR XML PATH(''), TYPE
        ).value('.', 'NVARCHAR(MAX)'), 1, 2, N'') AS InterestedExamNames
    FROM QualifiedUsers qu
),
ValidSubscribedExamNames AS (
    SELECT
        qu.UserId,
        STUFF((
            SELECT N'; ' + CAST(ae.ExamName AS NVARCHAR(MAX))
            FROM dbo.Exams ae -- All exams
            INNER JOIN dbo.UserSubscriptions us
                ON us.ExamId = ae.Id
               AND us.UserId = qu.UserId
            WHERE us.IsDeleted = 0
              AND (
                  us.SubscriptionEndDateUtc IS NULL
                  OR us.SubscriptionEndDateUtc >= GETUTCDATE()
              )
            ORDER BY ae.ExamName
            FOR XML PATH(''), TYPE
        ).value('.', 'NVARCHAR(MAX)'), 1, 2, N'') AS ValidSubscribedExamNames
    FROM QualifiedUsers qu
)
SELECT
    qu.EmailAddress,
    qu.PhoneNumber,
    ien.InterestedExamNames,
    COALESCE(vsen.ValidSubscribedExamNames, N'') AS ValidSubscribedExamNames
FROM QualifiedUsers qu
INNER JOIN InterestedExamNames ien
    ON ien.UserId = qu.UserId
LEFT JOIN ValidSubscribedExamNames vsen
    ON vsen.UserId = qu.UserId
ORDER BY qu.EmailAddress;