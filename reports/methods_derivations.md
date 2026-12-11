# Methods: two derivations (LO3) — report section scaffold

Scaffold for Mubarak's Methods subsection (M8, #15). The **equations and numbers** below are
ready to move into the IEEE template (#46). The prose here is the source of report section V.D.

Numbers come from `scripts/check_derivations.py` → `reports/derivation_checks.json`, run on the
final model's fitting rows (training + validation seasons, 1,000 site-days, 298 unhealthy).
The same formulas are written as code in `src/derivations.py` and tested in
`tests/test_derivations.py`.

**Notation.** $n$ site-days, $i = 1,\dots,n$. $\mathbf{x}_i \in \mathbb{R}^d$ is the feature
vector at 18:00 on day $D$ (after median fill, missing flags and scaling; $d = 16$).
$y_i \in \{0, 1\}$ is the label: 1 if day $D+1$'s mean PM2.5 is above 35 µg/m³.

---

## 1. Logistic regression (our final model)

### 1.1 The model
$$
p_i = P(y_i = 1 \mid \mathbf{x}_i) = \sigma(z_i), \qquad z_i = \mathbf{w}^\top \mathbf{x}_i + b,
\qquad \sigma(z) = \frac{1}{1 + e^{-z}}.
$$

Useful property: $\sigma'(z) = \sigma(z)\,(1 - \sigma(z))$.
*Proof:* $\sigma'(z) = \dfrac{e^{-z}}{(1+e^{-z})^2} = \dfrac{1}{1+e^{-z}}\cdot\dfrac{e^{-z}}{1+e^{-z}} = \sigma(z)(1-\sigma(z))$.

A probability suits the evening decision because the app can show "how sure", and the warning
line is chosen afterwards on the validation folds (M6) rather than fixed at 0.5. $z_i$ is the
log-odds, $\log\frac{p_i}{1-p_i} = z_i$, so each weight is the change in log-odds for one
standard deviation of its feature.

### 1.2 From likelihood to log-loss
Treat each $y_i$ as a Bernoulli draw with probability $p_i$:
$$
P(y_i \mid \mathbf{x}_i) = p_i^{\,y_i}(1-p_i)^{1-y_i}.
$$
Assuming the rows are independent (see the caveat below), the likelihood is the product, and
maximising it is the same as minimising the negative log-likelihood:
$$
\ell(\mathbf{w}, b) = -\sum_{i=1}^{n}\Big[y_i \log p_i + (1-y_i)\log(1-p_i)\Big].
$$
Substituting $\log p_i = z_i - \log(1+e^{z_i})$ and $\log(1-p_i) = -\log(1+e^{z_i})$ gives a
form that is easier to differentiate and safe to compute:
$$
\ell(\mathbf{w}, b) = \sum_{i=1}^{n}\Big[\log(1+e^{z_i}) - y_i z_i\Big].
$$

### 1.3 The L2 penalty scikit-learn adds
scikit-learn minimises
$$
J(\mathbf{w}, b) = \tfrac{1}{2}\lVert\mathbf{w}\rVert^2 + C\,\ell(\mathbf{w}, b),
$$
with $C = 0.1$ chosen by rolling-origin validation (M5, `reports/selected_model.json`). The
intercept is not penalised. Small $C$ = strong pull of the weights towards zero.

The penalty helps because the inputs move together (today's mean, the last 6 hours, the 3-day
and 7-day means) and there are only two training seasons. Without it, the weights could grow
large and cancel each other out, fitting noise in those seasons; the penalty keeps them small
and stable.

### 1.4 The gradient
By the chain rule, with $\partial z_i/\partial \mathbf{w} = \mathbf{x}_i$:
$$
\frac{\partial}{\partial z_i}\Big[\log(1+e^{z_i}) - y_i z_i\Big] = \frac{e^{z_i}}{1+e^{z_i}} - y_i = p_i - y_i.
$$
So
$$
\nabla_{\mathbf{w}} J = \mathbf{w} + C\sum_{i=1}^{n}(p_i - y_i)\,\mathbf{x}_i
= \mathbf{w} + C\,X^\top(\mathbf{p} - \mathbf{y}),
\qquad
\frac{\partial J}{\partial b} = C\sum_{i=1}^{n}(p_i - y_i).
$$

Each row pushes the weights by its error $p_i - y_i$ times its features: a missed unhealthy day
($y_i = 1$, small $p_i$) pulls the weights towards that day's pattern.

There is no closed-form solution, so $J$ is minimised iteratively (gradient descent:
$\mathbf{w} \leftarrow \mathbf{w} - \eta\nabla_{\mathbf{w}}J$; scikit-learn's L-BFGS solver uses
the same gradient plus curvature estimates). $J$ is convex: with respect to $\mathbf{w}$ its
Hessian is $I + C\,X^\top S X$ with $S = \mathrm{diag}(p_i(1-p_i)) \succeq 0$, which is positive
definite. So any minimum the solver finds is the global one.

At the minimum, $\partial J/\partial b = 0$ gives $\sum_i p_i = \sum_i y_i$: **the fitted
probabilities add up to the number of unhealthy days in the training rows.**

So on the training rows the model is right on average: its chances add up to the number of bad
days it saw. That is a first step towards calibration, not a guarantee for new data; the
calibration chart (`reports/figures/m7_03_calibration.png`, `notebooks/06_diagnostics.ipynb`)
checks it on the folds and the test season, where the chances stay roughly honest.

### 1.5 Check on our data (`reports/derivation_checks.json`)
| Check | Result |
|---|---|
| Largest gradient component at scikit-learn's solution | $1.1\times10^{-6}$ (vs 44.4 at random weights) |
| Formula vs finite differences (random weights) | max gap $1.6\times10^{-8}$ |
| Same weights as the saved M6 pipeline | max gap 0.0014 (M6 uses the default stopping tolerance) |
| Largest weights | last 6 h before 18:00: 0.97 · 7-day mean: 0.76 · today so far: 0.71 |

The check shows that the formula we derived is the one the library actually solves: it matches
finite differences, and it is effectively zero at scikit-learn's fitted weights.

**Caveat on independence.** Consecutive days at one site are not independent (an unhealthy
day is usually followed by another). This does not change the point estimate of the weights, but
it means naive standard errors would be too small; this is why our confidence intervals use a
week-block bootstrap (M6). Resampling whole weeks keeps runs of bad days together, so the
intervals reflect how few independent episodes we really have.

---

## 2. Decision-tree splits with Gini impurity (used in the decision tree, random forest)

### 2.1 Gini impurity of a node
For a node holding a set of rows $S$ with a share $p$ of unhealthy days,
$$
G(S) = 1 - \sum_{k\in\{0,1\}} p_k^2 = 1 - p^2 - (1-p)^2 = 2p(1-p).
$$
It is 0 when the node is pure ($p = 0$ or $1$) and largest, 0.5, at $p = 0.5$.

Interpretation: label a random row in the node by drawing a label at random with the node's
class shares; $G$ is the probability that this label is wrong:
$P(\text{wrong}) = p(1-p) + (1-p)p = 2p(1-p)$.

### 2.2 Impurity decrease of a split
A split on feature $j$ at threshold $t$ sends rows with $x_{ij} \le t$ left ($S_L$) and the rest
right ($S_R$). The tree picks the $(j, t)$ that maximises
$$
\Delta G(j, t) = G(S) - \frac{|S_L|}{|S|}G(S_L) - \frac{|S_R|}{|S|}G(S_R).
$$
Only midpoints between consecutive distinct values of $x_j$ need checking, since every
threshold in between gives the same partition. With rows sorted by $x_j$, running counts of
unhealthy days give every candidate's $\Delta G$ in one pass ($O(n\log n)$ per feature for the
sort). The tree then repeats this inside each child, greedily, until `max_depth` or
`min_samples_leaf` stops it.

$\Delta G \ge 0$ always, because $G$ is concave in $p$ and the parent's share is the weighted
average of the children's: $p = \frac{|S_L|}{|S|}p_L + \frac{|S_R|}{|S|}p_R$, so by Jensen's
inequality $G(p) \ge \frac{|S_L|}{|S|}G(p_L) + \frac{|S_R|}{|S|}G(p_R)$.

Searching all possible trees is far too slow (the number grows explosively with depth), so trees
are grown greedily, one best split at a time. The cost is that a split which only pays off two
levels further down can be missed.

### 2.3 Worked example: the root split on our data (`reports/derivation_checks.json`)
Parent: 1,000 site-days, 298 unhealthy, $p = 0.298$, $G = 2(0.298)(0.702) = 0.418$.

Best split found by hand over all 16 inputs (same as scikit-learn's): **today's PM2.5 so far
$\le 34.5$ µg/m³**.

| Node | Rows | Share unhealthy | Gini |
|---|---|---|---|
| Parent | 1,000 | 0.298 | 0.418 |
| Left (≤ 34.5) | 706 | 0.068 | 0.127 |
| Right (> 34.5) | 294 | 0.850 | 0.255 |

$$
\Delta G = 0.418 - 0.706(0.127) - 0.294(0.255) = 0.254.
$$
Runner-up: 7-day mean $\le 32.8$, $\Delta G = 0.248$.

Found from the data alone, the first split is almost exactly the naive rule at 35 µg/m³. That is
reassuring, because the model discovers the obvious physical signal by itself. It also explains
why the rule is so hard to beat: the single most useful question is the one the rule already
asks, and every further split only refines it.

---

## For the defence
Everyone should be able to answer, without notes:
- Why is the gradient $p_i - y_i$ times $\mathbf{x}_i$? (§1.4: chain rule through the sigmoid.)
- What does $C$ do, and why $C = 0.1$? (§1.3)
- Why is there one global minimum for logistic regression but not for a tree? (convex $J$ vs greedy search)
- What is Gini impurity, and what does $\Delta G$ measure? (§2.1–2.2)
