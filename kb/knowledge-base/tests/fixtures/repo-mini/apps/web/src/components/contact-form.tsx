import axios from 'axios';

export function ContactForm() {
  const dyn = (globalThis as any).endpoint as string;
  async function submit(values: unknown) {
    const response = await axios.post(`${process.env.NEXT_PUBLIC_CONTACT_API_URL}jp/contact` as string, values);
    const settings = await fetch(`/api/settings/?update=${Date.now()}`);
    await fetch(dyn);
    return response.status === 200 && settings.ok;
  }
  return <form onSubmit={() => submit({})} />;
}
