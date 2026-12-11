import { BedrockAgentCoreClient, InvokeAgentRuntimeCommand } from "@aws-sdk/client-bedrock-agentcore";
import { DynamoDBClient } from "@aws-sdk/client-dynamodb";
import { DynamoDBDocumentClient } from "@aws-sdk/lib-dynamodb";
import { handleChat } from "./chat.mjs";
import { createQuota } from "./quota.mjs";

const agentCore = new BedrockAgentCoreClient({ maxAttempts: 2 });
const quota = createQuota({
  client: DynamoDBDocumentClient.from(new DynamoDBClient({})),
  tableName: process.env.KIU_SESSIONS_TABLE,
  freeLimit: Number(process.env.KIU_FREE_QUERY_LIMIT),
});

const deps = {
  quota,
  runtimeArn: process.env.KIU_AGENT_RUNTIME_ARN,
  allowedOrigins: (process.env.KIU_ALLOWED_ORIGINS ?? "").split(",").map((s) => s.trim()).filter(Boolean),
  async invokeRuntime({ agentRuntimeArn, runtimeSessionId, payload }) {
    const res = await agentCore.send(
      new InvokeAgentRuntimeCommand({
        agentRuntimeArn,
        runtimeSessionId,
        contentType: "application/json",
        accept: "text/event-stream",
        payload: new TextEncoder().encode(payload),
      }),
    );
    return { contentType: res.contentType, stream: res.response };
  },
};

export const handler = awslambda.streamifyResponse(async (event, responseStream) => {
  const respond = (statusCode, headers) => awslambda.HttpResponseStream.from(responseStream, { statusCode, headers });
  await handleChat(event, respond, deps);
});
