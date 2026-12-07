import adapter from '@sveltejs/adapter-static';
import { sveltekit } from '@sveltejs/kit/vite';
import { defineConfig } from 'vite';

export default defineConfig({
	plugins: [
		sveltekit({
			compilerOptions: {
				runes: ({ filename }) =>
					filename.split(/[/\\]/).includes('node_modules') ? undefined : true
			},
			// Fully prerendered static site; Vercel serves web/build.
			adapter: adapter({ pages: 'build', assets: 'build', strict: true }),
			// inline the page's small stylesheets so nothing blocks the first paint
			inlineStyleThreshold: 30000
		})
	]
});
