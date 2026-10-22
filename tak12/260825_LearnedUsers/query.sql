WITH UserWithStreaks AS
(
    SELECT
        u.EmailAddress,
        u.Guid AS CustomerId,
        u.Id AS UserId,
        us.MaxStreak,
        us.Streak,
        us.LastLearnedDate
    FROM AbpUsers u
    INNER JOIN UserStreaks us
        ON us.UserId = u.Id
    WHERE us.LastLearnedDate >= '2026-07-08 00:00:00'
      AND us.MaxStreak >= 45
),

RankedAttempts AS
(
    SELECT
        qa.Id AS QuizAttemptId,
        qa.CustomerId,
        qa.QuizAttemptName AS AttemptName,
        qa.AttemptPoint,
        qa.AttemptType,
        qa.StartTimeUtc,
        qa.FinishTimeUtc,
        qa.UpdateTimeUtc,
        qa.TotalPoint,

        ROW_NUMBER() OVER
        (
            PARTITION BY
                qa.CustomerId,
                qa.AttemptType,
                qa.QuizAttemptName

            ORDER BY
                qa.StartTimeUtc,
                qa.Id
        ) AS AttemptRank,

        COUNT(*) OVER
        (
            PARTITION BY
                qa.CustomerId,
                qa.AttemptType,
                qa.QuizAttemptName
        ) AS TotalAttempts

    FROM QuizAttempts qa

    WHERE qa.UpdateTimeUtc >= '2026-07-07 17:00:00'
      AND qa.UpdateTimeUtc < '2026-08-21 17:00:00'

      AND
      (
          (qa.AttemptType = 1 OR qa.AttemptType = 3)
          OR
          qa.FinishTimeUtc IS NOT NULL
      )
),

Type1And3AttemptPoint AS
(
    SELECT
        qaq.QuizAttemptId,

        ROUND(
            AVG(
                CAST(qaq.CorrectFraction AS DECIMAL(18, 6))
            ) * 10, 1
        ) AS AttemptPoint

    FROM QuizAttemptQuestions qaq

    INNER JOIN RankedAttempts ra
        ON ra.QuizAttemptId = qaq.QuizAttemptId

    WHERE ra.AttemptType IN (1, 3)
      AND qaq.IsParent = 0

    GROUP BY qaq.QuizAttemptId
),

Attempts AS
(
    SELECT
        ra.QuizAttemptId,
        ra.CustomerId,
        ra.AttemptName,
        ra.UpdateTimeUtc,
        CASE
            WHEN ra.AttemptType IN (1, 3)
                THEN 1
            ELSE ra.TotalAttempts
        END AS TotalAttempts,

        CASE
            WHEN ra.AttemptType IN (1, 3)
                THEN t13.AttemptPoint
            ELSE ROUND(
                CAST(ra.AttemptPoint AS DECIMAL(18, 6)) / NULLIF(ra.TotalPoint, 0) * 10, 1
            )
        END AS AttemptPoint

    FROM RankedAttempts ra

    LEFT JOIN Type1And3AttemptPoint t13
        ON t13.QuizAttemptId = ra.QuizAttemptId

    WHERE
        ra.AttemptType != 2
        OR ra.AttemptRank = 1
)

SELECT
    uws.EmailAddress,
    uws.Streak,
    uws.MaxStreak,

    a.QuizAttemptId,
    a.AttemptName,
    a.AttemptPoint,
    DATEADD(HOUR, 7, a.UpdateTimeUtc) AS AttemptAt,
    a.TotalAttempts

FROM UserWithStreaks uws

LEFT JOIN Attempts a
    ON a.CustomerId = uws.CustomerId

ORDER BY
    uws.EmailAddress,
    a.AttemptName,
    a.QuizAttemptId;