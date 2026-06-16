/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      colors: {
        primary: '#10a37f',
        'primary-hover': '#0e8c6d',
        sidebar: '#f9f9f9',
        'chat-bg': '#ffffff',
        'msg-user': '#10a37f',
        'msg-bot': '#f1f5f9',
      },
    },
  },
  plugins: [require('@tailwindcss/typography')],
}
