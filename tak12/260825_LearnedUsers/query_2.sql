WITH UserWithStreaks AS
(
    SELECT
        u.EmailAddress,
        u.Guid AS CustomerId,
        u.Id AS UserId,
        us.MaxStreak,
        us.Streak
    FROM AbpUsers u
    INNER JOIN UserStreaks us
        ON us.UserId = u.Id
    WHERE us.LastLearnedDate >= '2026-07-08 00:00:00'
      AND us.MaxStreak >= 45
)
SELECT
    uws.EmailAddress,
    COUNT(DISTINCT qaq.QuestionId) AS LearnedQuestions
FROM UserWithStreaks uws
LEFT JOIN QuizAttemptQuestions qaq
    ON qaq.CustomerId = uws.CustomerId
    AND qaq.ModifiedTimeUtc >= '2026-07-07 17:00:00.000Z'
    AND qaq.ModifiedTimeUtc < '2026-08-21 17:00:00.000Z'
GROUP BY
    uws.EmailAddress
ORDER BY
    uws.EmailAddress;