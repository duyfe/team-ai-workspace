import express from 'express';
import { appRoutes } from './routes';

const app = express();
app.use(express.json());
app.use(appRoutes);

export const port = process.env.PORT || 3000;
export const zendeskBase = process.env.ZENDESK_BASE_URL;
export const zendeskToken = process.env.ZENDESK_TOKEN;
export default app;
