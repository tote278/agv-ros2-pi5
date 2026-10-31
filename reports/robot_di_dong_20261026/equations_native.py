"""Explicit semantic equations; avoids unsupported Unicode subscripts in math runs.
All numbered formulas mirror BANG_TINH_TOAN_KY_THUAT.md; no physical values changed.
"""
LATEX={
'2.1':r'a_y=v\omega;\quad M_{lat}=m a_y h_G;\quad M_{phuc\ hoi}\approx m g b',
'2.2':r'C=2\pi r=2\pi\cdot0{,}034=0{,}2136283\ \mathrm{m/vong}',
'2.3':r'v_b=\frac{C n}{60};\quad n=\frac{60v_b}{C}',
'2.4':r'n(v=0{,}10)=\frac{60\cdot0{,}10}{0{,}2136283}=28{,}086\ \mathrm{rpm}',
'2.5':r'v_L=r\Omega_L;\quad v_R=r\Omega_R',
'2.6':r'v=\frac{v_R+v_L}{2};\quad\omega=\frac{v_R-v_L}{s}',
'2.7':r'v_L=v-\frac{s\omega}{2};\quad v_R=v+\frac{s\omega}{2}',
'2.8':r'\Omega_L=\frac{v-s\omega/2}{r};\quad\Omega_R=\frac{v+s\omega/2}{r}',
'2.9':r'-\dot{x}\sin\theta+\dot{y}\cos\theta=0',
'2.10':r'\dot{x}=v\cos\theta;\quad\dot{y}=v\sin\theta;\quad\dot{\theta}=\omega',
'2.11':r'\dot{q}=\begin{bmatrix}\frac{r}{2}(\Omega_R+\Omega_L)\cos\theta\\\frac{r}{2}(\Omega_R+\Omega_L)\sin\theta\\\frac{r}{s}(\Omega_R-\Omega_L)\end{bmatrix}',
'2.12':r'x_{k+1}=x_k+v_k\Delta t\cos\theta_k;\quad y_{k+1}=y_k+v_k\Delta t\sin\theta_k;\quad\theta_{k+1}=\operatorname{wrap}(\theta_k+\omega_k\Delta t)',
'2.13':r'N_{x1}=11\cdot35{,}5=390{,}5;\quad N_{x2}=2\cdot11\cdot35{,}5=781;\quad N_{x4}=4\cdot11\cdot35{,}5=1562',
'2.14':r'\varepsilon_L=\frac{747{,}8-781}{781}\cdot100\%=-4{,}251\%;\quad\varepsilon_R=\frac{749{,}2-781}{781}\cdot100\%=-4{,}072\%',
'2.15':r'k_L=\frac{2\pi r}{C_L}=0{,}000285676\ \mathrm{m/count};\quad k_R=\frac{2\pi r}{C_R}=0{,}000285142\ \mathrm{m/count}',
'2.16':r'\Delta l_L=k_L\sigma_L\Delta c_L;\quad\Delta l_R=k_R\sigma_R\Delta c_R',
'2.17':r'v_L=\frac{\Delta l_L}{\Delta t};\quad v_R=\frac{\Delta l_R}{\Delta t};\quad n_i=\frac{60\Delta c_i}{C_i\Delta t}',
'2.18':r'\Delta d=\frac{\Delta l_R+\Delta l_L}{2};\quad\Delta\theta=\frac{\Delta l_R-\Delta l_L}{s}',
'2.19':r'x_{k+1}=x_k+\Delta d\cos(\theta_k+\Delta\theta/2);\quad y_{k+1}=y_k+\Delta d\sin(\theta_k+\Delta\theta/2)',
'2.20':r'W=mg;\quad N_{tong}\approx mg;\quad F_{rr}=C_{rr}mg',
'2.21':r'F=ma+C_{rr}mg+F_{phu}',
'2.22':r'\tau_b=\frac{Fr}{2};\quad\tau_{chon}\geq\frac{KFr}{2\eta}',
'2.23':r'\tau_{motor}\geq\frac{\tau_{out}}{i\eta_{hop\ so}}',
'2.24':r'\tau_{chon}=\frac{1{,}5m(0{,}25+0{,}02\cdot9{,}81)0{,}034}{2\cdot0{,}70}=0{,}0162544m\ \mathrm{N\cdot m}',
'3.1':r'u_L=\frac{v}{v_{max}}-\frac{\omega}{\omega_{max}};\quad u_R=\frac{v}{v_{max}}+\frac{\omega}{\omega_{max}}',
'4.1':r'\hat{x}_k^-=f(\hat{x}_{k-1},u_k);\quad P_k^-=F_kP_{k-1}F_k^T+Q_k',
'4.2':r'K_k=P_k^-H_k^T(H_kP_k^-H_k^T+R_k)^{-1};\quad\hat{x}_k=\hat{x}_k^-+K_k(z_k-h(\hat{x}_k^-))',
'4.3':r'l_k(c)=l_{k-1}(c)+\log\frac{p(c\mid z_k)}{1-p(c\mid z_k)}-l_0(c)',
'5.1':r'J(\pi)=\sum c(i,j);\quad g(j)=\min[g(j),g(i)+c(i,j)]',
'5.2':r'J_{local}(\tau)=\sum_k w_k C_k(\tau)',
}
# Keep long systems in one numbered equation but use several math lines.
LINE_SPLITS={'2.12':True,'2.15':True,'2.19':True,'4.2':True,'2.13':True,'2.14':True}

def native_math(number):
 from latex2mathml.converter import convert
 import mathml2omml
 from lxml import etree
 ns='http://schemas.openxmlformats.org/officeDocument/2006/math'
 def one(tex):
  om=mathml2omml.convert(convert(tex))
  om=om.replace('<m:oMath>', '<m:oMath xmlns:m="'+ns+'" xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">',1)
  root=etree.fromstring(om.encode())
  # latex2mathml mover accents become limUpp in generic conversion; use
  # OfficeMath accents so hats/dots do not render as broken upper limits.
  for lim in root.findall('.//{'+ns+'}limUpp'):
   mark=''.join(lim.find('{'+ns+'}lim').itertext())
   if mark not in ['^','˙']:continue
   acc=etree.Element('{'+ns+'}acc');pr=etree.SubElement(acc,'{'+ns+'}accPr');ch=etree.SubElement(pr,'{'+ns+'}chr');ch.set('{'+ns+'}val','\u0302' if mark=='^' else '\u0307')
   acc.append(lim.find('{'+ns+'}e'));lim.getparent().replace(lim,acc)
  return root
 tex=LATEX[number]
 if LINE_SPLITS.get(number):
  root=etree.Element('{'+ns+'}oMath',nsmap={'m':ns})
  arr=etree.SubElement(root,'{'+ns+'}eqArr')
  pr=etree.SubElement(arr,'{'+ns+'}eqArrPr');jc=etree.SubElement(pr,'{'+ns+'}baseJc');jc.set('{'+ns+'}val','center')
  for part in tex.split(r';\quad'):
   item=etree.SubElement(arr,'{'+ns+'}e')
   for child in one(part):item.append(child)
  return root
 return one(tex)
