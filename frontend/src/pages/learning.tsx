import { useState } from 'react'
import { Link } from 'react-router-dom'
import { CartesianGrid, Line, LineChart, ResponsiveContainer, Scatter, ScatterChart, Tooltip, XAxis, YAxis } from 'recharts'
import { humanNumber } from '../api'
import { Button, Field, PageHeading, Panel } from '../components/ui'
import { learningNotes } from '../learning-notes'

const lessons = [
  ['Supervised and unsupervised learning', 'Supervised learning has labelled outcomes. Classification predicts a class while regression predicts a number. Unsupervised learning looks for structure in unlabelled inputs.', 'Which task predicts house prices?', 'Regression, because the outcome is quantitative. Grouping homes without target labels is clustering.'],
  ['Linear regression', 'Find an intercept and coefficients by minimizing Σ(y − ŷ)². Ordinary least squares is easy to inspect, but extrapolation and collinearity can make its estimates unreliable.', 'What does a positive residual mean?', 'The observed value exceeds the prediction.'],
  ['Logistic regression', 'A linear score z becomes a probability via σ(z) = 1 / (1 + e⁻ᶻ). Fit coefficients by minimizing log loss and use a threshold to turn probabilities into labels.', 'Why use log loss?', 'It penalizes confident incorrect probabilities, and its gradient supports efficient optimization.'],
  ['Gradient descent', 'Compute the loss gradient and update θ ← θ − η∇L. A modest learning rate reduces loss steadily, while large steps can overshoot a minimum.', 'What does the learning rate control?', 'It sets how far each update moves along the negative gradient.'],
  ['K-nearest neighbors', 'Find the k closest observations in feature space. Vote for classification or average for regression. A brute-force prediction computes O(nd) distances for n rows and d features.', 'Why scale inputs for KNN?', 'Large feature units can dominate Euclidean distance even when the feature carries little information.'],
  ['Decision trees', 'Recursively choose splits that improve node purity, often using Gini impurity 1 − Σ p². A small tree is readable, while unrestricted depth can memorize the training data.', 'How can you curb overfitting?', 'Limit tree depth, require more rows per leaf, or prune the fitted tree.'],
  ['Naive Bayes', 'Estimate P(class | x) using the class prior and the product of feature likelihoods conditional on the class. Its independence assumption makes it fast but may weaken probability calibration.', 'What assumption is naive?', 'Features are assumed independent given the class.'],
  ['Support vector machine', 'Find a separating boundary that maximizes the margin. Kernel functions allow a nonlinear boundary. C controls the penalty for training violations.', 'What are support vectors?', 'Training points with nonzero dual coefficients that determine the boundary.'],
  ['Random forest', 'Train many trees on bootstrap samples and consider a random subset of features at each split. Aggregate predictions across trees to reduce variance.', 'Why randomize features?', 'It reduces correlation between trees, so averaging cancels more of their individual error.'],
  ['K-Means', 'Alternate between assigning each point to its nearest centroid and recomputing centroids as means. Each iteration takes roughly O(nkd) work and optimizes squared distance to centroids.', 'When does K-Means struggle?', 'Its Euclidean objective poorly captures elongated, non-convex, or unequally sized groups.'],
  ['PCA', 'Center the matrix, then find orthogonal directions of maximum variance. Project onto the leading directions. Scale inputs first when units would otherwise dominate variance.', 'Does high explained variance imply high prediction accuracy?', 'The principal axes maximize input variance. A useful target signal can occur in a low-variance direction.'],
  ['Bias and variance', 'A model with high bias can underfit both train and validation data. A model with high variance can fit train data far better than new data. Compare scores across several splits.', 'What does overfitting look like?', 'Low training error alongside meaningfully higher validation error.'],
  ['Regularization', 'Add a penalty to the objective. Ridge uses Σ w² and shrinks coefficients. Lasso uses Σ |w| and can push some coefficients to zero.', 'How do you choose a penalty strength?', 'Tune it on training folds or validation data, then use a separate test set for the final estimate.'],
  ['Cross-validation', 'Divide training rows into k folds. Fit on k − 1 folds and score the remaining fold until every fold has served as validation. Fit preprocessing within each fold.', 'Where does the test set belong?', 'Keep test rows separate from cross-validation and model selection.'],
  ['Evaluation metrics', 'Precision measures how many predicted positives are correct. Recall measures how many actual positives are found. F1 is their harmonic mean. MAE averages absolute error for regression.', 'Why report macro F1 for an imbalanced dataset?', 'It averages per-class F1 equally, making poor performance on smaller classes visible.'],
  ['Boosting and ensembles', 'Boosting fits sequential corrections. Voting combines independently trained models. Both require held-out evaluation and can still fail under distribution shift.', 'Does an ensemble guarantee better accuracy?', 'No. Validate the ensemble against its components on the same split and account for its extra complexity.'],
  ['Probability calibration', 'Calibration compares estimated probabilities with observed frequencies. Fit calibration on separate rows and assess it on held-out data. A threshold controls the final decision.', 'Can calibration use the final test labels?', 'No. Keep calibration fitting separate from the final test set to preserve an honest estimate.'],
]
const demos = ['Gradient descent', 'Decision boundary', 'Clustering iterations', 'Polynomial overfitting', 'PCA']
const linearX = [-2, -1.5, -1, -.5, 0, .5, 1, 1.5, 2]
const linearY = linearX.map((x, i) => 2 * x + 1 + Math.sin(i * 2) / 4)
const cloud = Array.from({ length: 72 }, (_, i) => {
  const band = i % 3 - 1, t = i * 2.17
  return { x: band * 2 + Math.cos(t) * (i % 7) / 8, y: band + Math.sin(t) * (i % 11) / 10 }
})
const examples = [
  ['Gradient descent', 'linear_gradient_descent', 'LinearRegression().fit(X, y)', 'Iris · predict petal length from sepal length'],
  ['Decision boundary', 'logistic_regression or knn', 'LogisticRegression().fit(X, y)', 'Iris · classify setosa vs. versicolor'],
  ['Clustering iterations', 'kmeans', 'KMeans(n_clusters=3, random_state=42).fit(X)', 'Wine · cluster measurements without the target'],
  ['Polynomial overfitting', 'linear_regression', 'make_pipeline(PolynomialFeatures(5), Ridge()).fit(X, y)', 'Diabetes · compare degrees on a held-out split'],
  ['PCA', 'np.linalg.svd(X - X.mean(axis=0), full_matrices=False)', 'PCA(n_components=2).fit_transform(X)', 'Wine · project standardized features onto two components'],
]

function gradient(rate: number) {
  let slope = 0, intercept = 0
  return Array.from({ length: 35 }, (_, iteration) => {
    const residuals = linearX.map((x, i) => slope * x + intercept - linearY[i])
    const loss = residuals.reduce((sum, x) => sum + x*x, 0) / residuals.length
    slope -= rate * 2 * residuals.reduce((sum, x, i) => sum + x * linearX[i], 0) / residuals.length
    intercept -= rate * 2 * residuals.reduce((sum, x) => sum + x, 0) / residuals.length
    return { x: iteration, y: loss }
  })
}

function cluster(iterations: number) {
  let centers = [cloud[0], cloud[4], cloud[9]]
  let groups: typeof cloud[] = []
  for (let step = 0; step <= iterations; step++) {
    groups = centers.map(() => [])
    for (const point of cloud) {
      const distances = centers.map((center) => (point.x-center.x)**2 + (point.y-center.y)**2)
      groups[distances.indexOf(Math.min(...distances))].push(point)
    }
    if (step < iterations) centers = groups.map((group, i) => group.length ? {
      x: group.reduce((sum, point) => sum + point.x, 0)/group.length,
      y: group.reduce((sum, point) => sum + point.y, 0)/group.length,
    } : centers[i])
  }
  return [...groups, centers]
}

function polynomial(degree: number) {
  const x = Array.from({ length: 9 }, (_, i) => -1 + i/4)
  const y = x.map((value, i) => Math.sin(3 * value) + Math.cos(i * 3) / 5)
  const design = x.map((value) => Array.from({ length: degree+1 }, (_, power) => value**power))
  const matrix = Array.from({ length: degree+1 }, (_, i) => [
    ...Array.from({ length: degree+1 }, (_, j) => design.reduce((a,row) => a + row[i]*row[j], 0)),
    design.reduce((a,row,j) => a + row[i]*y[j], 0),
  ])
  for (let col = 0; col <= degree; col++) {
    const pivot = matrix[col][col]
    matrix[col] = matrix[col].map((value) => value/pivot)
    for (let row = 0; row <= degree; row++) if (row !== col) {
      const factor = matrix[row][col]
      matrix[row] = matrix[row].map((value, j) => value - matrix[col][j] * factor)
    }
  }
  const curve = Array.from({ length: 61 }, (_, i) => {
    const value = -1 + i/30
    return { x: value, y: matrix.reduce((a,row,power) => a + row[degree+1] * value**power, 0) }
  })
  return [curve, x.map((value, i) => ({ x: value, y: y[i] }))]
}

function projection(angle: number) {
  const mean = cloud.reduce((a,p) => ({x:a.x+p.x/cloud.length,y:a.y+p.y/cloud.length}), {x:0,y:0})
  const centered = cloud.map(({x,y}) => ({x:x-mean.x,y:y-mean.y}))
  const xx = centered.reduce((a,p) => a+p.x*p.x,0), yy = centered.reduce((a,p) => a+p.y*p.y,0)
  const xy = centered.reduce((a,p) => a+p.x*p.y,0)
  const pc = .5 * Math.atan2(2*xy, xx-yy)
  const direction = pc + angle
  const projected = centered.map(({x,y}) => {
    const score = x*Math.cos(direction)+y*Math.sin(direction)
    return {x:score*Math.cos(direction),y:score*Math.sin(direction)}
  })
  return { groups: [centered, projected], variance: projected.reduce((a,p)=>a+p.x*p.x+p.y*p.y,0)/(xx+yy) }
}

const code = [
  'from ml_engine.education import linear_gradient_descent\nweights, losses = linear_gradient_descent(X, y, rate=0.05)',
  'from ml_engine.education import logistic_regression, knn\nweights = logistic_regression(X, y)\nlabels = knn(X, y, query, k=3)',
  'from ml_engine.education import kmeans\ncenters, labels = kmeans(X, k=3, iterations=8)',
  'import numpy as np\nfrom ml_engine.education import linear_regression\nfeatures = np.column_stack([x**p for p in range(1, 6)])\nweights = linear_regression(features, y)',
  'import numpy as np\ncentered = X - X.mean(axis=0)\n_, _, directions = np.linalg.svd(centered, full_matrices=False)\nprojection = centered @ directions[:2].T',
]

export default function LearningLab() {
  const [demo, setDemo] = useState(0)
  const [parameter, setParameter] = useState(6)
  const [topic, setTopic] = useState(0)
  const step = [100, 5, 12, 8, 24][demo]
  const minimum = demo === 4 ? 0 : 1
  const rate = Math.max(.005, parameter / 250)
  const threshold = parameter / 6
  const loss = gradient(rate)
  const line = cloud.filter(({x,y}) => y > -.45*x + threshold - .5)
  const pca = projection(parameter * Math.PI / 48)
  const data = demo === 1 ? [cloud.filter((point) => !line.includes(point)), line,
    [{ x: -3, y: 1.35 + threshold - .5 }, { x: 3, y: -1.35 + threshold - .5 }]] :
    demo === 2 ? cluster(parameter) : demo === 3 ? polynomial(parameter) : pca.groups

  return <>
    <PageHeading title="ML Learning Lab" description="Study the math, adjust a model, and prepare for your AI/ML viva."/>
    <div className="stack"><Panel title="Interactive demonstrations" description="These examples use deterministic synthetic points for teaching." className="stack">
      <div className="segmented">{demos.map((label, index) => <button key={label} aria-pressed={demo === index}
        onClick={() => { setDemo(index); setParameter([15, 3, 1, 2, 0][index]) }}>{label}</button>)}</div>
      <Field label={`${['Learning rate', 'Boundary offset', 'Iterations', 'Polynomial degree', 'Rotation from first component'][demo]} · ${demo === 0 ?
        humanNumber(rate) : demo === 1 ? humanNumber(threshold - .5) : demo === 4 ? `${humanNumber(parameter * 3.75)}°` : parameter}`}>
        <input type="range" min={minimum} max={step} value={parameter} onChange={(event) => setParameter(event.target.valueAsNumber)}/>
      </Field>
      {demo === 0 ? <ResponsiveContainer width="100%" height={265}><LineChart data={loss}><CartesianGrid stroke="var(--stroke)"/>
        <XAxis dataKey="x" label="Iteration"/><YAxis tickFormatter={humanNumber}/><Tooltip/>
        <Line type="linear" name="Mean squared error" dataKey="y" stroke="#a98bff" dot={false}/></LineChart></ResponsiveContainer> :
        <ResponsiveContainer width="100%" height={265}><ScatterChart><CartesianGrid stroke="var(--stroke)"/>
          <XAxis type="number" dataKey="x" tickFormatter={humanNumber}/><YAxis type="number" dataKey="y" tickFormatter={humanNumber}/>
          <Tooltip/>{data.map((rows, index) => <Scatter data={rows} key={index} name={demo === 4 ?
            ['Centered input', 'Projected score'][index] : demo === 2 ? index === 3 ? 'Centroids' : `Cluster ${index+1}` : `Series ${index+1}`}
            fill={['#a98bff','#45d7c4','#f29c72','#f1eaff'][index]} line={demo === 3 && index === 0 || demo === 1 && index === 2}/>)}
        </ScatterChart></ResponsiveContainer>}
      {demo === 4 && <p className="muted">Variance retained along this direction · {humanNumber(pca.variance * 100)}%</p>}
      <p className="muted">Dataset to try · {examples[demo][3]}</p>
      <Button asChild size="small"><Link to="/workspace/datasets">Open sample datasets</Link></Button>
    </Panel>
    <div className="split equal"><Panel title="NumPy implementation"><pre className="code-block">{code[demo]}</pre></Panel>
      <Panel title="Scikit-learn implementation"><pre className="code-block">{examples[demo][2]}</pre></Panel></div>
    <div className="split equal"><Panel title="Concepts" className="stack">
      <Field label="Topic"><select value={topic} onChange={(event) => setTopic(Number(event.target.value))}>
        {lessons.map(([heading], index) => <option value={index} key={heading}>{heading}</option>)}</select></Field>
      <div className="prose-content"><h3>{lessons[topic][0]}</h3><p>{lessons[topic][1]}</p>
        <h4>Mathematics</h4><p>{learningNotes[topic][0]}</p>
        <h4>Computational cost</h4><p>{learningNotes[topic][1]}</p>
        <h4>Worked example</h4><p>{learningNotes[topic][2]}</p>
        <p className="muted">n = rows, d = features, k = classes/clusters/neighbors, t = iterations, B = trees. Costs are teaching estimates and depend on the implementation.</p>
      </div>
    </Panel><Panel title="Viva preparation"><div className="stack prose-content">{lessons.map(([heading, , question, answer]) =>
      <details key={heading}><summary>{question}</summary><p>{answer}</p></details>)}</div></Panel></div></div>
  </>
}
