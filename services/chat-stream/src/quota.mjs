import { UpdateCommand } from "@aws-sdk/lib-dynamodb";

const TTL_SECONDS = 90 * 24 * 3600;

export class QuotaExceededError extends Error {}

// Reserva atomica de una consulta. El item es el mismo que usa la Lambda Python
// (session_id = "user#<sub>", user_id = <sub>), asi la cuota es una sola.
export function createQuota({ client, tableName, freeLimit, now = () => new Date() }) {
  const key = (userId) => ({ session_id: `user#${userId}`, user_id: userId });

  async function reserve(userId) {
    const date = now();
    try {
      await client.send(
        new UpdateCommand({
          TableName: tableName,
          Key: key(userId),
          UpdateExpression:
            "ADD queries_used :one SET #plan = if_not_exists(#plan, :free), created_at = if_not_exists(created_at, :now), #ttl = :ttl",
          ConditionExpression: "#plan = :pro OR attribute_not_exists(queries_used) OR queries_used < :limit",
          ExpressionAttributeNames: { "#plan": "plan", "#ttl": "ttl" },
          ExpressionAttributeValues: {
            ":one": 1,
            ":free": "free",
            ":pro": "pro",
            ":limit": freeLimit,
            ":now": date.toISOString(),
            ":ttl": Math.floor(date.getTime() / 1000) + TTL_SECONDS,
          },
        }),
      );
    } catch (err) {
      if (err?.name === "ConditionalCheckFailedException") throw new QuotaExceededError();
      throw err;
    }
  }

  async function refund(userId) {
    await client.send(
      new UpdateCommand({
        TableName: tableName,
        Key: key(userId),
        UpdateExpression: "ADD queries_used :minus",
        ConditionExpression: "queries_used > :zero",
        ExpressionAttributeValues: { ":minus": -1, ":zero": 0 },
      }),
    );
  }

  return { reserve, refund };
}
