import { BedrockRuntimeClient, ConverseCommand } from "@aws-sdk/client-bedrock-runtime";
import { buildPreviewPrompt, PROMPT_VERSION } from "./buildPrompt.mjs";
import { postProcessHtml } from "./postProcess.mjs";

const bedrock = new BedrockRuntimeClient({ region: process.env.AWS_REGION || "us-east-1" });
const MODEL_ID = process.env.modelId || "global.anthropic.claude-opus-4-6-v1";

export const handler = async (event) => {
  console.log("PreviewGenerator", JSON.stringify({ messageId: event?.messageId, appName: event?.appName }));

  const userPrompt =
    event.prompt || event.business?.prompt || "Generate a modern business web application";
  const domain =
    event.business?.businessDomain ||
    event.business?.category ||
    event.governance?.businessDomain ||
    "Business Services";
  const appName = event.appName || event.business?.businessName || "My Business";
  const brandColor = event.color || event.business?.brandColor || "#7c3aed";

  const prompt = buildPreviewPrompt({ domain, appName, brandColor, userPrompt });

  try {
    const response = await bedrock.send(
      new ConverseCommand({
        modelId: MODEL_ID,
        messages: [{ role: "user", content: [{ text: prompt }] }],
        inferenceConfig: {
          maxTokens: 16000,
          temperature: 0.55,
        },
      })
    );

    let html = response?.output?.message?.content?.[0]?.text;
    if (!html) {
      throw new Error("Model returned empty HTML");
    }

    html = postProcessHtml(html, { appName, brandColor });

    return {
      ...event,
      generatedAt: new Date().toISOString(),
      promptVersion: PROMPT_VERSION,
      html,
    };
  } catch (error) {
    console.error("PreviewGenerator error:", JSON.stringify(error, null, 2));
    throw error;
  }
};
