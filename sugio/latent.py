"""Experimental latent semantic analysis on the existing licensed catalog tags.

No external model, user data, inference provider or new dependency.
Not activated in the production API. Evaluate before integration.
"""
import numpy as np
from sklearn.decomposition import TruncatedSVD
from sklearn.preprocessing import normalize
from sklearn.metrics.pairwise import cosine_similarity

class LatentRanker:
    def __init__(self,catalog,dimensions=32):
        self.catalog=catalog
        matrix=catalog.engine.matrix.astype(np.float32)
        size=min(dimensions,matrix.shape[0]-1,matrix.shape[1]-1)
        if size<2:raise ValueError("Not enough catalog features for latent ranking")
        model=TruncatedSVD(n_components=size,n_iter=7,random_state=2026)
        self.vectors=np.asarray(normalize(model.fit_transform(matrix)),dtype=np.float32)
        if not np.isfinite(self.vectors).all():raise ValueError("Invalid latent vectors")
        self.explained_variance=float(model.explained_variance_ratio_.sum())
        self.dimensions=size

    def recommend(self,seeds,exclude=(),negative=(),count=24,variety=.65,genre="",format="",max_episodes=None,exclude_genres=(),max_minutes=None):
        c=self.catalog
        if not seeds:raise ValueError("Choose at least one favorite")
        indices=[c.index(i) for i in dict.fromkeys(seeds)]
        if any(c.adult[i] for i in indices):raise ValueError("Explicit catalog entries are not supported")
        matrix=c.engine.matrix
        lexical=cosine_similarity(matrix[indices],matrix)
        latent=np.clip(self.vectors[indices]@self.vectors.T,0,1)
        mixed=.80*lexical+.20*latent
        # Preserve the proven lexical relevance floor; do not admit unrelated titles
        # solely because dimensionality reduction creates a spurious match.
        strongest=lexical.max(axis=0)
        scores=mixed.mean(axis=0)
        neg_idx=[c.by_id[i] for i in dict.fromkeys(negative) if i in c.by_id]
        if neg_idx:
            penalty=.80*cosine_similarity(matrix[neg_idx],matrix)+.20*np.clip(self.vectors[neg_idx]@self.vectors.T,0,1)
            penalty=penalty.max(axis=0)
        else:penalty=np.zeros(len(c.df))
        score=.78*scores+.15*mixed.max(axis=0)+.07*c.engine.quality_norm-.18*penalty
        blocked=set(seeds)|set(exclude)|set(negative)
        rows=c._select(indices,mixed,scores,strongest,score,blocked,count,variety,genre,format,max_episodes,exclude_genres,max_minutes)
        for row in rows:
            i=c.by_id[row["id"]]
            row["lexical_similarity"]=round(float(lexical[:,i].mean()),3)
            row["latent_similarity"]=round(float(latent[:,i].mean()),3)
            row["reason"]+="; experimental 80% lexical + 20% latent tag affinity"
        return rows
