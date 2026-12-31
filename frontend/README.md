# InstallJail frontend

Run `npm ci` and `npm run dev` from this directory with a supported Node.js installation. Open `http://localhost:5173`. Run `node --test analysis.test.js` for client tests and `npm run build` for production. The production host must serve index.html for application routes and its exact HTTPS origin must be allowed by the Render backend.

## Using the API

1. Open New analysis and connect with the deployed backend's **API_TOKEN**. The client sends it as a Bearer credential only to https://installjail.onrender.com/api/v1. Reload or disconnect to clear it. Keep worker credentials on workers and avoid putting secrets in Vite environment variables.
2. Submit one npm name with an optional tag or exact version, or upload one supported file. Uploads send the file to Render. Registry jobs wait for a separate worker.
3. Open the report when available. History can resume tracking a recent job after a reload. Stopping tracking leaves the server job running. Partial and failed jobs can include reports.
4. Check the integration modes, warnings and overall assessment. Mock components supply no live evidence. The original JSON preserves the server response.

Only use this client with trusted operators who are authorized to access the shared API and job history. For a public interface, keep the shared credential in an authenticated server-side proxy.
