-- Tables for the research results
-- Stores small, curated research metadata only. Raw datasets, parquet files,
-- model binaries, and large generated artifacts remain outside Supabase.

CREATE TABLE IF NOT EXISTS public.research_experiments (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id UUID NULL REFERENCES auth.users(id) ON DELETE SET NULL,
    experiment_id TEXT NOT NULL,
    run_id TEXT NOT NULL UNIQUE,
    task TEXT NOT NULL,
    dataset_id TEXT NOT NULL,
    model_stage TEXT NULL,
    seed INTEGER NULL,
    status TEXT NOT NULL DEFAULT 'indexed',
    config_path TEXT NULL,
    run_dir TEXT NULL,
    metrics_path TEXT NULL,
    analysis_path TEXT NULL,
    explanations_path TEXT NULL,
    processed_metadata_path TEXT NULL,
    metrics_summary JSONB NOT NULL DEFAULT '{}'::jsonb,
    artifact_paths JSONB NOT NULL DEFAULT '{}'::jsonb,
    dataset_summary JSONB NOT NULL DEFAULT '{}'::jsonb,
    limitations JSONB NOT NULL DEFAULT '[]'::jsonb,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    indexed_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX IF NOT EXISTS idx_research_experiments_dataset_task
    ON public.research_experiments(dataset_id, task);
CREATE INDEX IF NOT EXISTS idx_research_experiments_experiment_id
    ON public.research_experiments(experiment_id);
CREATE INDEX IF NOT EXISTS idx_research_experiments_run_id
    ON public.research_experiments(run_id);
CREATE INDEX IF NOT EXISTS idx_research_experiments_created_at
    ON public.research_experiments(created_at DESC);
CREATE INDEX IF NOT EXISTS idx_research_experiments_metrics_summary
    ON public.research_experiments USING GIN(metrics_summary);

CREATE TABLE IF NOT EXISTS public.model_versions (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    experiment_id UUID NOT NULL REFERENCES public.research_experiments(id) ON DELETE CASCADE,
    model_name TEXT NOT NULL,
    model_version TEXT NOT NULL,
    task TEXT NOT NULL,
    dataset_id TEXT NOT NULL,
    model_family TEXT NULL,
    model_stage TEXT NULL,
    model_type TEXT NULL,
    artifact_path TEXT NULL,
    model_card_path TEXT NULL,
    training_dataset TEXT NULL,
    hyperparameters JSONB NOT NULL DEFAULT '{}'::jsonb,
    metrics_summary JSONB NOT NULL DEFAULT '{}'::jsonb,
    explainability_summary JSONB NOT NULL DEFAULT '{}'::jsonb,
    analysis_summary JSONB NOT NULL DEFAULT '{}'::jsonb,
    is_active BOOLEAN NOT NULL DEFAULT false,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT model_versions_experiment_model_unique UNIQUE (experiment_id, model_name)
);

CREATE INDEX IF NOT EXISTS idx_model_versions_dataset_task_model
    ON public.model_versions(dataset_id, task, model_name);
CREATE INDEX IF NOT EXISTS idx_model_versions_model_stage
    ON public.model_versions(model_stage);
CREATE INDEX IF NOT EXISTS idx_model_versions_is_active
    ON public.model_versions(is_active);

CREATE TABLE IF NOT EXISTS public.model_outputs (
    id UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    experiment_id UUID NOT NULL REFERENCES public.research_experiments(id) ON DELETE CASCADE,
    model_version_id UUID NULL REFERENCES public.model_versions(id) ON DELETE CASCADE,
    scan_id UUID NULL REFERENCES public.scans(id) ON DELETE SET NULL,
    report_id UUID NULL,
    sample_id TEXT NOT NULL,
    row_id INTEGER NULL,
    task TEXT NOT NULL,
    dataset_id TEXT NOT NULL,
    model_name TEXT NOT NULL,
    prediction INTEGER NULL,
    prediction_label TEXT NULL,
    true_label INTEGER NULL,
    confidence DOUBLE PRECISION NULL,
    risk_score DOUBLE PRECISION NULL,
    error_type TEXT NULL,
    top_features JSONB NOT NULL DEFAULT '[]'::jsonb,
    rule_matches JSONB NOT NULL DEFAULT '[]'::jsonb,
    explanation JSONB NOT NULL DEFAULT '{}'::jsonb,
    artifact_path TEXT NULL,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    CONSTRAINT model_outputs_experiment_model_sample_unique UNIQUE (experiment_id, model_name, sample_id)
);

CREATE INDEX IF NOT EXISTS idx_model_outputs_sample_id
    ON public.model_outputs(sample_id);
CREATE INDEX IF NOT EXISTS idx_model_outputs_dataset_task_model
    ON public.model_outputs(dataset_id, task, model_name);
CREATE INDEX IF NOT EXISTS idx_model_outputs_error_type
    ON public.model_outputs(error_type);
CREATE INDEX IF NOT EXISTS idx_model_outputs_confidence
    ON public.model_outputs(confidence DESC);

ALTER TABLE public.research_experiments ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.model_versions ENABLE ROW LEVEL SECURITY;
ALTER TABLE public.model_outputs ENABLE ROW LEVEL SECURITY;

DROP POLICY IF EXISTS "Users can read own or public research experiments"
    ON public.research_experiments;
CREATE POLICY "Users can read own or public research experiments"
    ON public.research_experiments
    FOR SELECT
    TO authenticated
    USING (user_id IS NULL OR user_id = auth.uid());

DROP POLICY IF EXISTS "Users can read own or public model versions"
    ON public.model_versions;
CREATE POLICY "Users can read own or public model versions"
    ON public.model_versions
    FOR SELECT
    TO authenticated
    USING (
        EXISTS (
            SELECT 1
            FROM public.research_experiments re
            WHERE re.id = model_versions.experiment_id
              AND (re.user_id IS NULL OR re.user_id = auth.uid())
        )
    );

DROP POLICY IF EXISTS "Users can read own or public model outputs"
    ON public.model_outputs;
CREATE POLICY "Users can read own or public model outputs"
    ON public.model_outputs
    FOR SELECT
    TO authenticated
    USING (
        EXISTS (
            SELECT 1
            FROM public.research_experiments re
            WHERE re.id = model_outputs.experiment_id
              AND (re.user_id IS NULL OR re.user_id = auth.uid())
        )
    );

GRANT SELECT ON public.research_experiments TO authenticated;
GRANT SELECT ON public.model_versions TO authenticated;
GRANT SELECT ON public.model_outputs TO authenticated;
