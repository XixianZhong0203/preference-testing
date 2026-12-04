// Minimal model transport. Credentials stay in process memory and never enter logs.
import fs from 'node:fs';
const input = JSON.parse(fs.readFileSync(0, 'utf8'));
const cfg = input.config;
const key = (process.env[cfg.key_env] || cfg.fallback_key || '').trim();
const base = cfg.base_url || process.env[cfg.base_url_env];
if (!base || !key) {
  process.stdout.write(JSON.stringify({ok:false,error:'missing_model_configuration'}));
  process.exit(2);
}
let body = {model:cfg.model,messages:input.messages,
  temperature:cfg.temperature ?? 0,max_completion_tokens:cfg.max_completion_tokens ?? 2048};
if (cfg.reasoning_effort) body.reasoning_effort=cfg.reasoning_effort;
// cfg.extra_body: optional backward-compatible merge into the OpenAI-compatible
// transport ONLY (e.g. chat_template_kwargs for disabling Qwen thinking). It may
// add new keys but must never override fixed ones or credential-looking values;
// other transports rebuild body and are unaffected.
if (cfg.transport !== 'gemini-native' && cfg.transport !== 'anthropic-messages') {
  const extra = cfg.extra_body;
  if (extra && typeof extra === 'object' && !Array.isArray(extra)) {
    const protectedKeys = ['model','messages','temperature','api_key','apikey','authorization','auth_token','access_token','token','key'];
    for (const [k,v] of Object.entries(extra)) {
      if (protectedKeys.includes(k.toLowerCase())) continue;
      body[k]=v;
    }
  }
}
try {
  let url=base.replace(/\/$/,'')+'/chat/completions';
  let headers={'Content-Type':'application/json',Authorization:'Bearer '+key};
  if (cfg.transport==='gemini-native') {
    url='https://generativelanguage.googleapis.com/v1beta/models/'+encodeURIComponent(cfg.model)+':generateContent';
    headers={'Content-Type':'application/json','x-goog-api-key':key};
    body={contents:input.messages.filter(m=>m.role!=='system').map(m=>({role:m.role==='assistant'?'model':'user',parts:[{text:m.content}]})),
      systemInstruction:{parts:[{text:input.messages.filter(m=>m.role==='system').map(m=>m.content).join('\n')}]},
      generationConfig:{temperature:cfg.temperature??0,maxOutputTokens:cfg.max_completion_tokens??2048,responseMimeType:'application/json'}};
  }
  if (cfg.transport==='anthropic-messages') {
    url=base.replace(/\/$/,'')+'/messages';
    headers={'Content-Type':'application/json','x-api-key':key,'anthropic-version':'2023-06-01'};
    body={model:cfg.model,max_tokens:cfg.max_completion_tokens??2048,temperature:cfg.temperature??0,
      system:input.messages.filter(m=>m.role==='system').map(m=>m.content).join('\n'),messages:input.messages.filter(m=>m.role!=='system')};
  }
  const response = await fetch(url, {
    method:'POST',headers,
    body:JSON.stringify(body),signal:AbortSignal.timeout(120000)
  });
  const data=await response.json();
  if (!response.ok) {
    // Provider error text can echo request details: only publish the status and machine-readable type.
    process.stdout.write(JSON.stringify({ok:false,status:response.status,error:'provider_http_error',
      error_type:data.error?.type || data.error?.status || null}));
    process.exitCode=1;
  } else {
    const content=cfg.transport==='gemini-native'
      ? (data.candidates?.[0]?.content?.parts??[]).filter(x=>x.text&&!x.thought).map(x=>x.text).join('')
      : cfg.transport==='anthropic-messages' ? (data.content??[]).filter(x=>x.type==='text').map(x=>x.text).join('')
      : data.choices?.[0]?.message?.content ?? '';
    process.stdout.write(JSON.stringify({ok:true,content,
      response_id:data.id??data.responseId,model:data.model??data.modelVersion,usage:data.usage??data.usageMetadata,
      finish_reason:data.choices?.[0]?.finish_reason??data.candidates?.[0]?.finishReason??data.stop_reason,
      system_fingerprint:data.system_fingerprint ?? null}));
  }
} catch (error) {
  process.stdout.write(JSON.stringify({ok:false,error:error.name}));
  process.exitCode=1;
}

