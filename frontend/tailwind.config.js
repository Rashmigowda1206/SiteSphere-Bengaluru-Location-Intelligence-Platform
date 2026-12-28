/** @type {import('tailwindcss').Config} */
export default {
  content: ['./index.html', './src/**/*.{js,ts,jsx,tsx}'],
  theme: {
    extend: {
      colors: {
        urban: {
          bg: '#F7F9FC',
          sidebar: '#FFFFFF',
          card: '#FFFFFF',
          primary: '#3267DB',
          secondary: '#5A8DEE',
          mint: '#37B99B',
          teal: '#24AFA5',
          lightBlue: '#EAF1FF',
          lightGreen: '#E8F7F2',
          lightPurple: '#F0EDFF',
          text: '#17243A',
          muted: '#78869B',
          border: '#E5EAF1',
          success: '#20A779',
          warning: '#F2A541',
          critical: '#E65B6A',
        },
      },
      fontFamily: {
        sans: ['Inter', 'system-ui', 'sans-serif'],
        display: ['Manrope', 'Inter', 'system-ui', 'sans-serif'],
      },
      borderRadius: {
        card: '14px',
      },
      boxShadow: {
        card: '0 1px 3px rgba(23, 36, 58, 0.04), 0 4px 14px rgba(23, 36, 58, 0.03)',
        cardHover: '0 6px 20px rgba(23, 36, 58, 0.07)',
      },
    },
  },
  plugins: [],
};
