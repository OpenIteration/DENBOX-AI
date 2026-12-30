// An answer as JSON of a given form. Only Node 18 or newer is needed. Before: export DENBOX_KEY=…  (denbox keys new node)
const url = process.env.DENBOX_URL ?? 'http://127.0.0.1:11633'
const schema = { type: 'object', properties: { colours: { type: 'array', items: { type: 'string', maxLength: 12 }, minItems: 3, maxItems: 3 } }, required: ['colours'], additionalProperties: false }
const answer = await fetch(url + '/v1/chat/completions', {
  method: 'POST',
  headers: { 'Content-Type': 'application/json', Authorization: 'Bearer ' + process.env.DENBOX_KEY },
  body: JSON.stringify({ model: 'denbox', max_tokens: 200, messages: [{ role: 'user', content: 'Name three colours.' }], response_format: { type: 'json_schema', json_schema: { name: 'colours', schema } } }),
})
const got = await answer.json()
if (!answer.ok) throw new Error(got.error.message)
console.log(JSON.parse(got.choices[0].message.content).colours)
