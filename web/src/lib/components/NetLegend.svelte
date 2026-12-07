<!-- Key for the chapter 4 network: shape and colour per node type -->
<span class="mono legend">
	<span><i class="l-loan"></i>loan</span> <span><i class="l-bank"></i>bank</span>
	<span><i class="l-other"></i>other app</span> <span><i class="l-tr"></i>tracker</span>
	<span><i class="l-twin"></i>SDK twin</span>
</span>

<style>
	.legend {
		font-size: 0.75rem;
	}
	.legend span {
		white-space: nowrap;
	}
	.legend i {
		display: inline-block;
		width: 10px;
		height: 10px;
		margin: 0 0.25rem 0 0.6rem;
		vertical-align: -1px;
		border-radius: 50%;
	}
	.l-loan {
		background: var(--coral);
	}
	.l-bank {
		background: var(--moss);
		border-radius: 0 !important;
	}
	.l-other {
		background: var(--steel);
	}
	.l-tr {
		background: var(--paper);
		opacity: 0.75;
	}
	.l-twin {
		border: 2px solid var(--amber);
	}
</style>
